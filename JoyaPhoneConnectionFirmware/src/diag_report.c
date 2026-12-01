#include "diag_report.h"
#include "flash_memory.h"
#include <errno.h>
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/random/random.h>
#include <zephyr/settings/settings.h>
#include <zephyr/sys/crc.h>

#define REPORT_KEY "joya_diag/report"
/* Flash I/O runs only on this low-priority queue. Callers never wait for NVS. */
K_THREAD_STACK_DEFINE(report_stack, 2048);
static struct k_work_q report_queue;
static K_SEM_DEFINE(report_io, 1, 1);
static K_SEM_DEFINE(report_done, 0, 1);
static struct k_spinlock report_lock;
static diag_report_t current_report;
static diag_report_t pending_report;
static bool available;
static bool queue_started;
static int save_result;

static void report_save_handler(struct k_work *work);
K_WORK_DEFINE(report_save_work, report_save_handler);

void diag_report_start(void)
{
    if (queue_started) return;
    k_work_queue_start(&report_queue, report_stack,
                       K_THREAD_STACK_SIZEOF(report_stack), 6, NULL);
    queue_started = true;
}

static uint32_t report_crc(diag_report_t *report)
{
    uint32_t stored = report->crc32;
    report->crc32 = 0;
    uint32_t crc = crc32_ieee((const uint8_t *)report, sizeof(*report));
    report->crc32 = stored;
    return crc;
}

static int report_settings_set(const char *name, size_t len,
                               settings_read_cb read_cb, void *cb_arg)
{
    const char *next;
    if (!settings_name_steq(name, "report", &next) || next) return -ENOENT;
    if (len != sizeof(diag_report_t)) return 0;
    diag_report_t loaded;
    if (read_cb(cb_arg, &loaded, sizeof(loaded)) != sizeof(loaded)) return 0;
    if (loaded.version != DIAG_REPORT_FORMAT ||
        loaded.count > DIAG_REPORT_STORAGE_RECORDS ||
        loaded.reason < DIAG_REPORT_SOFTWARE ||
        loaded.reason > DIAG_REPORT_CRITICAL_BATTERY ||
        loaded.report_id == 0 || loaded.crc32 != report_crc(&loaded)) return 0;
    k_spinlock_key_t key = k_spin_lock(&report_lock);
    current_report = loaded;
    available = true;
    k_spin_unlock(&report_lock, key);
    return 0;
}
SETTINGS_STATIC_HANDLER_DEFINE(joya_diag, "joya_diag", NULL,
                               report_settings_set, NULL, NULL);

void diag_report_clear_ram(void)
{
    k_spinlock_key_t key = k_spin_lock(&report_lock);
    available = false;
    memset(&current_report, 0, sizeof(current_report));
    k_spin_unlock(&report_lock, key);
}

bool diag_report_available(void)
{
    k_spinlock_key_t key = k_spin_lock(&report_lock);
    bool result = available;
    k_spin_unlock(&report_lock, key);
    return result;
}

bool diag_report_copy(diag_report_t *out)
{
    if (!out) return false;
    k_spinlock_key_t key = k_spin_lock(&report_lock);
    bool result = available;
    if (result) *out = current_report;
    k_spin_unlock(&report_lock, key);
    return result;
}

int diag_report_save(enum diag_report_reason reason)
{
    if (!storage_is_persistent_available() || !queue_started) return -ENODEV;
    if (k_sem_take(&report_io, K_NO_WAIT) != 0) return -EBUSY;
    memset(&pending_report, 0, sizeof(pending_report));
    pending_report.version = DIAG_REPORT_FORMAT;
    pending_report.reason = reason;
    pending_report.uptime_ms = k_uptime_get_32();
    pending_report.count = diag_snapshot_recent(pending_report.records,
                                     CONFIG_JOYA_DIAG_REPORT_MAX_RECORDS,
                                     &pending_report.boot_id);
    pending_report.report_id = ((uint64_t)sys_rand32_get() << 32) | sys_rand32_get();
    k_spinlock_key_t key = k_spin_lock(&report_lock);
    if (pending_report.report_id == 0 ||
        (available && pending_report.report_id == current_report.report_id))
        pending_report.report_id = available ? current_report.report_id + 1u : 1u;
    k_spin_unlock(&report_lock, key);
    if (pending_report.report_id == 0) pending_report.report_id = 1;
    pending_report.crc32 = report_crc(&pending_report);
    k_sem_reset(&report_done);
    if (k_work_submit_to_queue(&report_queue, &report_save_work) <= 0) {
        k_sem_give(&report_io);
        return -EIO;
    }
    return 0;
}

static void report_save_handler(struct k_work *work)
{
    ARG_UNUSED(work);
    int err = settings_save_one(REPORT_KEY, &pending_report, sizeof(pending_report));
    if (err == 0) {
        k_spinlock_key_t key = k_spin_lock(&report_lock);
        current_report = pending_report;
        available = true;
        k_spin_unlock(&report_lock, key);
    }
    save_result = err;
    k_sem_give(&report_done);
    k_sem_give(&report_io);
}

int diag_report_save_before_reboot(enum diag_report_reason reason)
{
    int err = diag_report_save(reason);
    if (err) return err;
    if (k_sem_take(&report_done, K_MSEC(100)) != 0) return -ETIMEDOUT;
    return save_result;
}

int diag_report_confirm(uint64_t id)
{
    if (k_sem_take(&report_io, K_NO_WAIT) != 0) return -EBUSY;
    k_spinlock_key_t key = k_spin_lock(&report_lock);
    bool same = available && current_report.report_id == id;
    k_spin_unlock(&report_lock, key);
    int err = !same ? -ENOENT :
              !storage_is_persistent_available() ? -ENODEV :
              settings_delete(REPORT_KEY);
    if (err == 0) {
        key = k_spin_lock(&report_lock);
        available = false;
        memset(&current_report, 0, sizeof(current_report));
        k_spin_unlock(&report_lock, key);
    }
    k_sem_give(&report_io);
    return err;
}

int diag_report_reset_history(void)
{
    if (!storage_is_persistent_available()) return -ENODEV;
    if (k_sem_take(&report_io, K_NO_WAIT) != 0) return -EBUSY;
    int err = settings_delete(REPORT_KEY);
    if (err == 0) {
        k_spinlock_key_t key = k_spin_lock(&report_lock);
        available = false;
        memset(&current_report, 0, sizeof(current_report));
        k_spin_unlock(&report_lock, key);
        diag_history_reset();
    }
    k_sem_give(&report_io);
    return err;
}
