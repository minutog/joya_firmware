#include "diag_ble.h"
#include "diag_history.h"
#include "diag_report.h"
#include "ble_driver.h"
#include "flash_memory.h"
#include "ota_access.h"
#include "diagnostics.h"

#include <errno.h>
#include <string.h>
#include <zephyr/bluetooth/gatt.h>
#include <zephyr/kernel.h>
#include <zephyr/sys/byteorder.h>

#define IDLE_MS 120000u
#define RETRY_MS 150u
#define MAX_RECORDS_PER_NOTIFY 4u

enum transfer_state { TRANSFER_IDLE, TRANSFER_ACTIVE, TRANSFER_DONE,
                      TRANSFER_CANCELLED, TRANSFER_OVERWRITTEN };

static struct bt_uuid_128 service_uuid = BT_UUID_INIT_128(BT_UUID_JOYA_HISTORY_SERVICE_VAL);
static struct bt_uuid_128 info_uuid = BT_UUID_INIT_128(BT_UUID_JOYA_HISTORY_INFO_VAL);
static struct bt_uuid_128 ctrl_uuid = BT_UUID_INIT_128(BT_UUID_JOYA_HISTORY_CTRL_VAL);
static struct bt_uuid_128 data_uuid = BT_UUID_INIT_128(BT_UUID_JOYA_HISTORY_DATA_VAL);

static K_MUTEX_DEFINE(history_mutex);
static struct bt_conn *owner;
static bool registered;
static uint8_t transfer_state;
static uint32_t cursor, end_next, eligible_next, anchor_first;
static uint32_t generation, last_activity_ms;
static bool sending, notification_pending;
static bool report_transfer;
static bool report_confirmable;
static uint64_t confirmable_report_id;
static bool flash_action_pending;
static diag_report_t report_snapshot;

static void transfer_handler(struct k_work *work);
static void idle_handler(struct k_work *work);
static void close_handler(struct k_work *work);
K_WORK_DELAYABLE_DEFINE(transfer_work, transfer_handler);
K_WORK_DELAYABLE_DEFINE(idle_work, idle_handler);
K_WORK_DELAYABLE_DEFINE(close_work, close_handler);

static uint32_t get32(const uint8_t *p) { return sys_get_le32(p); }
static void put32(uint8_t *p, uint32_t v) { sys_put_le32(v, p); }

static void touch_locked(void)
{
    last_activity_ms = k_uptime_get_32();
    (void)k_work_reschedule(&idle_work, K_MSEC(IDLE_MS));
}

/* A queued final notification is not complete until its BLE callback runs. */
static void finish_completed_locked(void)
{
    if (transfer_state != TRANSFER_ACTIVE || cursor < end_next ||
        sending || notification_pending) return;
    if (report_transfer) {
        report_confirmable = true;
        confirmable_report_id = report_snapshot.report_id;
        report_transfer = false;
        transfer_state = TRANSFER_IDLE;
        cursor = end_next = eligible_next = anchor_first = 0;
        generation++;
    } else {
        transfer_state = TRANSFER_DONE;
    }
}

/* INFO is 24 bytes: a minimum-MTU client reads it with an ATT Read Blob. */
static ssize_t info_read(struct bt_conn *conn, const struct bt_gatt_attr *attr,
                         void *buf, uint16_t len, uint16_t offset)
{
    if (!ble_is_authenticated_conn(conn)) return BT_GATT_ERR(BT_ATT_ERR_AUTHORIZATION);
    uint8_t info[24] = {1, sizeof(diag_record_t)};
    k_mutex_lock(&history_mutex, K_FOREVER);
    if (!registered || owner != conn) {
        k_mutex_unlock(&history_mutex);
        return BT_GATT_ERR(BT_ATT_ERR_AUTHORIZATION);
    }
    if (flash_action_pending) {
        k_mutex_unlock(&history_mutex);
        return BT_GATT_ERR(BT_ATT_ERR_UNLIKELY);
    }
    diag_range_t range;
    diag_get_range(&range);
    if (!report_transfer && transfer_state == TRANSFER_ACTIVE && range.first > cursor) {
        transfer_state = TRANSFER_OVERWRITTEN;
        generation++;
    }
    info[2] = report_transfer ? TRANSFER_IDLE : transfer_state;
    info[3] = (is_in_emergency() ? 1u : 0u) |
              (diag_report_available() ? 2u : 0u);
    put32(info + 4, diag_boot_id());
    put32(info + 8, range.first);
    put32(info + 12, range.next);
    put32(info + 16, k_uptime_get_32());
    put32(info + 20, report_transfer ? 0 : end_next);
    touch_locked();
    k_mutex_unlock(&history_mutex);
    return bt_gatt_attr_read(conn, attr, buf, len, offset, info, sizeof(info));
}

/* CTRL READ: current report metadata, independent of HISTORY_INFO's 24 bytes. */
static ssize_t ctrl_read(struct bt_conn *conn, const struct bt_gatt_attr *attr,
                         void *buf, uint16_t len, uint16_t offset)
{
    if (!ble_is_authenticated_conn(conn)) return BT_GATT_ERR(BT_ATT_ERR_AUTHORIZATION);
    k_mutex_lock(&history_mutex, K_FOREVER);
    if (!registered || owner != conn) {
        k_mutex_unlock(&history_mutex);
        return BT_GATT_ERR(BT_ATT_ERR_AUTHORIZATION);
    }
    if (flash_action_pending) {
        k_mutex_unlock(&history_mutex);
        return BT_GATT_ERR(BT_ATT_ERR_UNLIKELY);
    }
    diag_report_t report;
    if (report_transfer) report = report_snapshot;
    else if (!diag_report_copy(&report)) {
        k_mutex_unlock(&history_mutex);
        return BT_GATT_ERR(BT_ATT_ERR_ATTRIBUTE_NOT_FOUND);
    }
    if (!report_transfer && report_confirmable &&
        report.report_id != confirmable_report_id) report_confirmable = false;
    uint8_t meta[24] = {report.version, report.reason, report.count,
                        report_transfer ? transfer_state :
                        report_confirmable ? TRANSFER_DONE : TRANSFER_IDLE};
    sys_put_le64(report.report_id, meta + 4);
    put32(meta + 12, report.boot_id);
    put32(meta + 16, report.uptime_ms);
    put32(meta + 20, report_transfer ? cursor :
          report_confirmable ? report.count : 0);
    touch_locked();
    k_mutex_unlock(&history_mutex);
    return bt_gatt_attr_read(conn, attr, buf, len, offset, meta, sizeof(meta));
}

static ssize_t ctrl_write(struct bt_conn *conn, const struct bt_gatt_attr *attr,
                          const void *buf, uint16_t len, uint16_t offset,
                          uint8_t flags)
{
    uint32_t received_at = k_uptime_get_32();
    ARG_UNUSED(attr);
    ARG_UNUSED(flags);
    if (!ble_is_authenticated_conn(conn)) return BT_GATT_ERR(BT_ATT_ERR_AUTHORIZATION);
    if (offset != 0) return BT_GATT_ERR(BT_ATT_ERR_INVALID_OFFSET);
    if (!len) return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
    const uint8_t *p = buf;
    if ((p[0] == 1 && len != 5) || ((p[0] == 2 || p[0] == 3) && len != 9) ||
        ((p[0] == 4 || p[0] == 5 || p[0] == 6) && len != 1) ||
        (p[0] == 7 && len != 9)) {
        return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
    }
    if (p[0] < 1 || p[0] > 7) return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
    k_mutex_lock(&history_mutex, K_FOREVER);
    if (!registered || owner != conn) {
        k_mutex_unlock(&history_mutex);
        return BT_GATT_ERR(BT_ATT_ERR_AUTHORIZATION);
    }
    if (flash_action_pending) {
        k_mutex_unlock(&history_mutex);
        return BT_GATT_ERR(BT_ATT_ERR_UNLIKELY);
    }
    if ((p[0] == 2 || p[0] == 3) && get32(p + 1) != diag_boot_id()) {
        k_mutex_unlock(&history_mutex);
        return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
    }
    diag_range_t range;
    diag_get_range(&range);
    if (p[0] == 5) {
        if (is_in_emergency() || ota_access_is_update_active() ||
            transfer_state == TRANSFER_ACTIVE ||
            sending || notification_pending) {
            k_mutex_unlock(&history_mutex);
            return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
        }
        flash_action_pending = true;
        k_mutex_unlock(&history_mutex);
        int err = diag_report_reset_history();
        k_mutex_lock(&history_mutex, K_FOREVER);
        flash_action_pending = false;
        if (err == 0 && owner == conn) {
            transfer_state = TRANSFER_IDLE;
            report_transfer = false;
            report_confirmable = false;
            confirmable_report_id = 0;
            cursor = end_next = eligible_next = anchor_first = 0;
            generation++;
            touch_locked();
        }
        k_mutex_unlock(&history_mutex);
        if (err != 0) return BT_GATT_ERR(BT_ATT_ERR_UNLIKELY);
        diagnostics_request_time_reference();
        return len;
    }
    if (p[0] == 6) {
        if (transfer_state == TRANSFER_ACTIVE ||
            sending || notification_pending || !diag_report_copy(&report_snapshot)) {
            k_mutex_unlock(&history_mutex);
            return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
        }
        report_transfer = true;
        if (report_confirmable &&
            confirmable_report_id != report_snapshot.report_id) report_confirmable = false;
        cursor = 0;
        end_next = report_snapshot.count;
        eligible_next = 0;
        transfer_state = end_next ? TRANSFER_ACTIVE : TRANSFER_DONE;
        if (!end_next) {
            report_confirmable = true;
            confirmable_report_id = report_snapshot.report_id;
            report_transfer = false;
            transfer_state = TRANSFER_IDLE;
        }
        generation++;
        touch_locked();
        k_mutex_unlock(&history_mutex);
        if (end_next) (void)k_work_reschedule(&transfer_work, K_NO_WAIT);
        return len;
    }
    if (p[0] == 7) {
        if (!report_confirmable || report_transfer ||
            get32(p + 1) != (uint32_t)confirmable_report_id ||
            get32(p + 5) != (uint32_t)(confirmable_report_id >> 32)) {
            k_mutex_unlock(&history_mutex);
            return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
        }
        flash_action_pending = true;
        uint64_t id = confirmable_report_id;
        k_mutex_unlock(&history_mutex);
        int err = diag_report_confirm(id);
        k_mutex_lock(&history_mutex, K_FOREVER);
        flash_action_pending = false;
        if (err != 0) {
            k_mutex_unlock(&history_mutex);
            return BT_GATT_ERR(err == -ENOENT ? BT_ATT_ERR_VALUE_NOT_ALLOWED :
                               BT_ATT_ERR_UNLIKELY);
        }
        report_confirmable = false;
        confirmable_report_id = 0;
        if (owner == conn) touch_locked();
        k_mutex_unlock(&history_mutex);
        return len;
    }
    if (p[0] == 1) {
        touch_locked();
        k_mutex_unlock(&history_mutex);
        diag_record_at(DIAG_EV_TIME_SYNC, 0, get32(p + 1), received_at);
        return len;
    }
    if (p[0] == 2) {
        if (sending || notification_pending ||
            (report_transfer && transfer_state == TRANSFER_ACTIVE)) {
            k_mutex_unlock(&history_mutex);
            return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
        }
        report_transfer = false;
        uint32_t from = get32(p + 5);
        if (from < range.first || from > range.next) {
            k_mutex_unlock(&history_mutex);
            return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
        }
        if (anchor_first < range.first || eligible_next < range.first) {
            anchor_first = range.first;
            eligible_next = range.first;
        }
        cursor = from;
        end_next = range.next;
        transfer_state = from == end_next ? TRANSFER_DONE : TRANSFER_ACTIVE;
        generation++;
        touch_locked();
        k_mutex_unlock(&history_mutex);
        if (from != range.next) (void)k_work_reschedule(&transfer_work, K_NO_WAIT);
        return len;
    }
    if (p[0] == 3) {
        if (report_transfer) {
            k_mutex_unlock(&history_mutex);
            return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
        }
        uint32_t through = get32(p + 5);
        if (sending || notification_pending ||
            (transfer_state != TRANSFER_ACTIVE && transfer_state != TRANSFER_DONE) ||
            anchor_first != range.first || through < range.first ||
            through >= eligible_next || through >= range.next) {
            k_mutex_unlock(&history_mutex);
            return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
        }
        diag_discard_through(through);
        anchor_first = through + 1u;
        touch_locked();
        k_mutex_unlock(&history_mutex);
        return len;
    }
    if (transfer_state == TRANSFER_ACTIVE) generation++;
    transfer_state = TRANSFER_CANCELLED;
    report_transfer = false;
    cursor = end_next = eligible_next = anchor_first = 0;
    touch_locked();
    k_mutex_unlock(&history_mutex);
    return len;
}

static void ccc_changed(const struct bt_gatt_attr *attr, uint16_t value)
{
    ARG_UNUSED(attr);
    if (value == BT_GATT_CCC_NOTIFY) {
        (void)k_work_reschedule(&transfer_work, K_NO_WAIT);
    }
}

static struct bt_gatt_attr attrs[] = {
    BT_GATT_PRIMARY_SERVICE(&service_uuid),
    BT_GATT_CHARACTERISTIC(&info_uuid.uuid, BT_GATT_CHRC_READ,
                           BT_GATT_PERM_READ, info_read, NULL, NULL),
    BT_GATT_CHARACTERISTIC(&ctrl_uuid.uuid, BT_GATT_CHRC_READ | BT_GATT_CHRC_WRITE,
                           BT_GATT_PERM_READ | BT_GATT_PERM_WRITE, ctrl_read, ctrl_write, NULL),
    BT_GATT_CHARACTERISTIC(&data_uuid.uuid, BT_GATT_CHRC_NOTIFY,
                           BT_GATT_PERM_NONE, NULL, NULL, NULL),
    BT_GATT_CCC(ccc_changed, BT_GATT_PERM_READ | BT_GATT_PERM_WRITE),
};
static struct bt_gatt_service service = BT_GATT_SERVICE(attrs);

static void encode_record(uint8_t *out, const diag_record_t *r)
{
    put32(out, r->seq);
    put32(out + 4, r->uptime_ms);
    sys_put_le16(r->event_id, out + 8);
    sys_put_le16(r->battery_mv, out + 10);
    out[12] = r->fsm_state;
    out[13] = r->context;
    sys_put_le16(r->arg16, out + 14);
    put32(out + 16, r->arg32);
}

static void release_send(void)
{
    k_mutex_lock(&history_mutex, K_FOREVER);
    sending = false;
    k_mutex_unlock(&history_mutex);
}

static void notification_complete(struct bt_conn *conn, void *user_data)
{
    ARG_UNUSED(user_data);
    k_mutex_lock(&history_mutex, K_FOREVER);
    notification_pending = false;
    if (owner == conn) finish_completed_locked();
    bool again = registered && owner == conn &&
                 transfer_state == TRANSFER_ACTIVE;
    bool closing = !owner && registered;
    k_mutex_unlock(&history_mutex);
    if (again) (void)k_work_reschedule(&transfer_work, K_MSEC(30));
    if (closing) (void)k_work_reschedule(&close_work, K_NO_WAIT);
}

static void transfer_handler(struct k_work *work)
{
    ARG_UNUSED(work);
    struct bt_conn *conn;
    uint32_t seq, limit, epoch;
    bool is_report;
    k_mutex_lock(&history_mutex, K_FOREVER);
    if (!registered || !owner || transfer_state != TRANSFER_ACTIVE ||
        notification_pending) {
        k_mutex_unlock(&history_mutex);
        return;
    }
    conn = bt_conn_ref(owner);
    sending = true;
    seq = cursor;
    limit = end_next;
    epoch = generation;
    is_report = report_transfer;
    k_mutex_unlock(&history_mutex);

    if (!bt_gatt_is_subscribed(conn, &attrs[6], BT_GATT_CCC_NOTIFY)) {
        release_send();
        bt_conn_unref(conn);
        (void)k_work_reschedule(&transfer_work, K_SECONDS(1));
        return;
    }
    diag_range_t range;
    diag_get_range(&range);
    if (!is_report && seq < range.first) {
        k_mutex_lock(&history_mutex, K_FOREVER);
        if (generation == epoch && owner == conn) {
            transfer_state = TRANSFER_OVERWRITTEN;
            generation++;
        }
        k_mutex_unlock(&history_mutex);
        release_send();
        bt_conn_unref(conn);
        return;
    }
    uint16_t mtu = bt_gatt_get_mtu(conn);
    unsigned max_records = mtu > 3 ? (mtu - 3) / sizeof(diag_record_t) : 0;
    if (max_records > MAX_RECORDS_PER_NOTIFY) max_records = MAX_RECORDS_PER_NOTIFY;
    if (max_records == 0) {
        release_send();
        bt_conn_unref(conn);
        return;
    }
    uint8_t payload[MAX_RECORDS_PER_NOTIFY * sizeof(diag_record_t)];
    unsigned count = 0;
    while (count < max_records && seq + count < limit) {
        diag_record_t rec;
        if (is_report) rec = report_snapshot.records[seq + count];
        else if (diag_read(seq + count, &rec) != 0) break;
        encode_record(payload + count * sizeof(rec), &rec);
        count++;
    }
    if (count == 0) {
        diag_get_range(&range);
        if (!is_report && seq < range.first) {
            k_mutex_lock(&history_mutex, K_FOREVER);
            if (generation == epoch && owner == conn) {
                transfer_state = TRANSFER_OVERWRITTEN;
                generation++;
            }
            k_mutex_unlock(&history_mutex);
            release_send();
            bt_conn_unref(conn);
            return;
        }
        release_send();
        (void)k_work_reschedule(&transfer_work, K_MSEC(RETRY_MS));
        bt_conn_unref(conn);
        return;
    }
    struct bt_gatt_notify_params params = {
        .attr = &attrs[6], .data = payload,
        .len = count * sizeof(diag_record_t),
        .func = notification_complete,
    };
    k_mutex_lock(&history_mutex, K_FOREVER);
    if (generation != epoch || owner != conn ||
        transfer_state != TRANSFER_ACTIVE) {
        sending = false;
        k_mutex_unlock(&history_mutex);
        bt_conn_unref(conn);
        return;
    }
    notification_pending = true;
    k_mutex_unlock(&history_mutex);
    int err = bt_gatt_notify_cb(conn, &params);
    k_mutex_lock(&history_mutex, K_FOREVER);
    if (err != 0) notification_pending = false;
    if (generation == epoch && owner == conn && transfer_state == TRANSFER_ACTIVE) {
        if (err == 0) {
            uint32_t new_cursor = seq + count;
            if (seq <= eligible_next && new_cursor > eligible_next) {
                eligible_next = new_cursor;
            }
            cursor = new_cursor;
            touch_locked();
        }
    }
    bool again = generation == epoch && owner == conn && transfer_state == TRANSFER_ACTIVE;
    sending = false;
    if (generation == epoch && owner == conn) finish_completed_locked();
    k_mutex_unlock(&history_mutex);
    bt_conn_unref(conn);
    if (again && err != 0)
        (void)k_work_reschedule(&transfer_work, K_MSEC(RETRY_MS));
}

static void close_handler(struct k_work *work)
{
    ARG_UNUSED(work);
    k_mutex_lock(&history_mutex, K_FOREVER);
    if (!owner && registered && !sending && !notification_pending &&
        !flash_action_pending) {
        int err = bt_gatt_service_unregister(&service);
        if (err == 0) registered = false;
        else (void)k_work_reschedule(&close_work, K_MSEC(RETRY_MS));
    } else if (!owner && registered) {
        (void)k_work_reschedule(&close_work, K_MSEC(RETRY_MS));
    }
    k_mutex_unlock(&history_mutex);
}

static void idle_handler(struct k_work *work)
{
    ARG_UNUSED(work);
    struct bt_conn *conn = NULL;
    k_mutex_lock(&history_mutex, K_FOREVER);
    if (owner) {
        uint32_t elapsed = k_uptime_get_32() - last_activity_ms;
        if (elapsed < IDLE_MS) {
            (void)k_work_reschedule(&idle_work, K_MSEC(IDLE_MS - elapsed));
        } else {
            conn = owner;
            owner = NULL;
            if (transfer_state == TRANSFER_ACTIVE) transfer_state = TRANSFER_CANCELLED;
            generation++;
        }
    }
    k_mutex_unlock(&history_mutex);
    if (conn) {
        bt_conn_unref(conn);
        (void)k_work_reschedule(&close_work, K_NO_WAIT);
    }
}

int diag_ble_enable(struct bt_conn *conn)
{
    if (!ble_is_authenticated_conn(conn)) return -EACCES;
    k_mutex_lock(&history_mutex, K_FOREVER);
    if (flash_action_pending) {
        k_mutex_unlock(&history_mutex);
        return -EBUSY;
    }
    if (!registered) {
        int err = bt_gatt_service_register(&service);
        if (err) {
            k_mutex_unlock(&history_mutex);
            return err;
        }
        registered = true;
    }
    if (owner && owner != conn) {
        k_mutex_unlock(&history_mutex);
        return -EBUSY;
    }
    if (!owner) {
        owner = bt_conn_ref(conn);
        /* A new connection must not confirm a prior connection's transfer. */
        transfer_state = TRANSFER_IDLE;
        report_transfer = false;
        report_confirmable = false;
        confirmable_report_id = 0;
        cursor = end_next = eligible_next = anchor_first = 0;
        generation++;
    }
    touch_locked();
    k_mutex_unlock(&history_mutex);
    return 0;
}

void diag_ble_disable(void)
{
    struct bt_conn *conn;
    k_mutex_lock(&history_mutex, K_FOREVER);
    conn = owner;
    owner = NULL;
    if (transfer_state == TRANSFER_ACTIVE) transfer_state = TRANSFER_CANCELLED;
    report_transfer = false;
    report_confirmable = false;
    confirmable_report_id = 0;
    generation++;
    k_mutex_unlock(&history_mutex);
    if (conn) bt_conn_unref(conn);
    (void)k_work_reschedule(&close_work, K_NO_WAIT);
}

void diag_ble_on_disconnect(struct bt_conn *conn)
{
    k_mutex_lock(&history_mutex, K_FOREVER);
    bool owned = owner == conn;
    k_mutex_unlock(&history_mutex);
    if (owned) diag_ble_disable();
}
