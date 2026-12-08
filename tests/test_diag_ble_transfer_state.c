#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <sys/types.h>
#include <zephyr/bluetooth/gatt.h>
#include <zephyr/sys/byteorder.h>
#include "diag_history.h"
#include "diag_report.h"

/* Supply only the dependencies used by diag_ble.c. */
#define JOYA_DIAG_BLE_H
#define BLE_DRIVER_H
#define FLASH_MEMORY_H
#define OTA_ACCESS_H
#define DIAGNOSTICS_H
#define BT_UUID_JOYA_HISTORY_SERVICE_VAL 0
#define BT_UUID_JOYA_HISTORY_INFO_VAL 0
#define BT_UUID_JOYA_HISTORY_CTRL_VAL 0
#define BT_UUID_JOYA_HISTORY_DATA_VAL 0
bool ble_is_authenticated_conn(struct bt_conn *conn);
bool is_in_emergency(void);
bool ota_access_is_update_active(void);
void diagnostics_request_time_reference(void);

#include "../firmware/src/diag_ble.c"

static struct bt_conn connection;
static diag_report_t stored_report;
static bool report_available = true;
static bool notify_inline;
static void (*notify_callback)(struct bt_conn *, void *);

uint32_t k_uptime_get_32(void) { return 5000; }
uint32_t sys_rand32_get(void) { return 100; }
bool ble_is_authenticated_conn(struct bt_conn *conn) { return conn == &connection; }
bool is_in_emergency(void) { return false; }
bool ota_access_is_update_active(void) { return false; }
void diagnostics_request_time_reference(void) {}
bool diag_report_available(void) { return report_available; }
bool diag_report_copy(diag_report_t *out)
{ if (report_available) *out = stored_report; return report_available; }
int diag_report_confirm(uint64_t id)
{ if (!report_available || id != stored_report.report_id) return -ENOENT;
  report_available = false; return 0; }
int diag_report_reset_history(void)
{ report_available = false; diag_history_reset(); return 0; }
int bt_gatt_notify_cb(struct bt_conn *conn, struct bt_gatt_notify_params *params)
{
    assert(conn == &connection && notify_callback == NULL);
    notify_callback = params->func;
    if (notify_inline) {
        notify_callback = NULL;
        params->func(conn, NULL);
    }
    return 0;
}

static void complete_notify(void)
{
    assert(notify_callback);
    void (*callback)(struct bt_conn *, void *) = notify_callback;
    notify_callback = NULL;
    callback(&connection, NULL);
}

static void write_ctrl(const uint8_t *bytes, size_t len)
{
    assert(ctrl_write(&connection, &attrs[4], bytes, len, 0, 0) == (ssize_t)len);
}

static uint8_t info_state(void)
{
    uint8_t bytes[24];
    assert(info_read(&connection, &attrs[2], bytes, sizeof(bytes), 0) == 24);
    return bytes[2];
}

static uint8_t report_state(void)
{
    uint8_t bytes[24];
    assert(ctrl_read(&connection, &attrs[4], bytes, sizeof(bytes), 0) == 24);
    assert(sys_get_le32(bytes + 20) <= stored_report.count);
    return bytes[3];
}

static void prepare_report(unsigned count)
{
    report_available = true;
    stored_report = (diag_report_t){ .version = 1, .count = count,
                                    .reason = DIAG_REPORT_WATCHDOG,
                                    .report_id = 1234, .boot_id = 77 };
    for (unsigned i = 0; i < count; ++i)
        stored_report.records[i].seq = 8 + i;
}

int main(void)
{
    diag_history_init(0, 1);
    diag_history_reset();
    diag_record(DIAG_EV_BUTTON, 0, 1);
    prepare_report(2);
    assert(diag_ble_enable(&connection) == 0);

    uint8_t report_start[] = {6};
    write_ctrl(report_start, sizeof(report_start));
    transfer_handler(&transfer_work.work);
    assert(notification_pending && report_state() == TRANSFER_ACTIVE);
    complete_notify();
    transfer_handler(&transfer_work.work);
    assert(notification_pending && report_state() == TRANSFER_ACTIVE);
    /* A queued last packet cannot yet be followed by another transfer. */
    uint8_t ram_start[9] = {2};
    sys_put_le32(diag_boot_id(), ram_start + 1);
    sys_put_le32(1, ram_start + 5);
    assert(ctrl_write(&connection, &attrs[4], ram_start, sizeof(ram_start), 0, 0) < 0);
    complete_notify();
    assert(!notification_pending && !report_transfer && report_confirmable);
    assert(info_state() == TRANSFER_IDLE && end_next == 0);
    assert(report_state() == TRANSFER_DONE);

    write_ctrl(ram_start, sizeof(ram_start));
    transfer_handler(&transfer_work.work);
    complete_notify();
    assert(info_state() == TRANSFER_DONE && report_state() == TRANSFER_DONE);
    write_ctrl(ram_start, sizeof(ram_start));
    transfer_handler(&transfer_work.work);
    complete_notify();
    assert(info_state() == TRANSFER_DONE && report_state() == TRANSFER_DONE);
    uint8_t confirm[9] = {7};
    sys_put_le64(stored_report.report_id, confirm + 1);
    write_ctrl(confirm, sizeof(confirm));
    assert(info_state() == TRANSFER_DONE && !report_available);

    /* A completed RAM download also permits the manual reset. */
    uint8_t reset[] = {5};
    write_ctrl(reset, sizeof(reset));
    assert(info_state() == TRANSFER_IDLE);
    assert(ctrl_write(&connection, &attrs[4], confirm, sizeof(confirm), 0, 0) < 0);

    /* Early callbacks must not leave notification_pending stuck. */
    prepare_report(1);
    notify_inline = true;
    write_ctrl(report_start, sizeof(report_start));
    transfer_handler(&transfer_work.work);
    assert(!notification_pending && report_state() == TRANSFER_DONE);
    assert(info_state() == TRANSFER_IDLE);
    write_ctrl(report_start, sizeof(report_start));
    transfer_handler(&transfer_work.work);
    assert(!notification_pending && report_state() == TRANSFER_DONE);
    write_ctrl(reset, sizeof(reset));
    assert(!report_available);
    assert(ctrl_write(&connection, &attrs[4], confirm, sizeof(confirm), 0, 0) < 0);
    prepare_report(1);
    write_ctrl(report_start, sizeof(report_start));
    transfer_handler(&transfer_work.work);
    uint8_t cancel[] = {4};
    write_ctrl(cancel, sizeof(cancel));
    uint8_t info[24];
    assert(info_read(&connection, &attrs[2], info, sizeof(info), 0) == 24);
    assert(info[2] == TRANSFER_CANCELLED && sys_get_le32(info + 20) == 0);
    return 0;
}
