#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include "diag_history.h"

static uint8_t flash_value[24 + 20 * CONFIG_JOYA_DIAG_REPORT_MAX_RECORDS];
static bool flash_valid, storage_available = true, fail_write, fail_delete, emergency;
static uint32_t random_number = 10;

bool storage_is_persistent_available(void) { return storage_available; }
bool is_in_emergency(void) { return emergency; }
uint32_t sys_rand32_get(void) { return ++random_number; }
uint32_t k_uptime_get_32(void) { return 1000; }
uint32_t crc32_ieee(const uint8_t *data, size_t len)
{
    uint32_t crc = 0xFFFFFFFFu;
    for (size_t i = 0; i < len; ++i) {
        crc ^= data[i];
        for (unsigned b = 0; b < 8; ++b)
            crc = (crc >> 1) ^ (0xEDB88320u & -(crc & 1u));
    }
    return ~crc;
}
int settings_save_one(const char *name, const void *value, size_t len)
{
    assert(strcmp(name, "joya_diag/report") == 0 && len == sizeof(flash_value));
    if (fail_write) return -EIO;
    memcpy(flash_value, value, len);
    flash_valid = true;
    return 0;
}
int settings_delete(const char *name)
{
    assert(strcmp(name, "joya_diag/report") == 0);
    if (fail_delete) return -EIO;
    flash_valid = false;
    return 0;
}

#include "../firmware/src/diag_report.c"

static int flash_read(void *arg, void *out, size_t len)
{
    (void)arg;
    if (!flash_valid) return -ENOENT;
    memcpy(out, flash_value, len);
    return (int)len;
}

int main(void)
{
    diag_history_init(0, 1);
    diag_report_start();
    diag_history_reset();
    for (unsigned i = 0; i < 3; ++i) diag_record(DIAG_EV_BUTTON, 0, i);
    assert(diag_report_save(DIAG_REPORT_SOFTWARE) == 0);
    diag_report_t report;
    assert(diag_report_copy(&report) && report.count == 3);
    assert(report.records[0].arg32 == 0 && report.records[2].arg32 == 2);
    uint64_t first_id = report.report_id;

    diag_report_clear_ram(); /* Simulated reboot and Settings reload. */
    assert(!diag_report_available());
    assert(report_settings_set("report", sizeof(flash_value), flash_read, NULL) == 0);
    assert(diag_report_copy(&report) && report.report_id == first_id);
    flash_value[30] ^= 1;
    diag_report_clear_ram();
    assert(report_settings_set("report", sizeof(flash_value), flash_read, NULL) == 0);
    assert(!diag_report_available());
    flash_value[30] ^= 1;
    assert(report_settings_set("report", sizeof(flash_value), flash_read, NULL) == 0);
    assert(diag_report_available());
    diag_history_reset();
    assert(diag_report_available()); /* Independent of the RAM ring. */

    for (unsigned i = 0; i < 20; ++i) diag_record(DIAG_EV_BUTTON, 0, i);
    assert(diag_report_save(DIAG_REPORT_WATCHDOG) == 0);
    assert(diag_report_copy(&report) && report.count == 10);
    assert(report.records[0].arg32 == 10 && report.records[9].arg32 == 19);
    assert(report.report_id != first_id);
    uint64_t second_id = report.report_id;

    fail_write = true;
    assert(diag_report_save_before_reboot(DIAG_REPORT_OTA) == -EIO);
    fail_write = false;
    assert(diag_report_copy(&report) && report.report_id == second_id);
    emergency = true;
    assert(diag_report_save(DIAG_REPORT_WATCHDOG) == 0);
    assert(diag_report_copy(&report) && report.reason == DIAG_REPORT_WATCHDOG);
    assert(diag_report_save_before_reboot(DIAG_REPORT_SOFTWARE) == 0);
    assert(diag_report_copy(&report) && report.reason == DIAG_REPORT_SOFTWARE);
    assert(diag_report_save_before_reboot(DIAG_REPORT_OTA) == 0);
    assert(diag_report_copy(&report) && report.reason == DIAG_REPORT_OTA);
    assert(diag_report_save(DIAG_REPORT_CRITICAL_BATTERY) == 0);
    assert(diag_report_copy(&report) && report.reason == DIAG_REPORT_CRITICAL_BATTERY);
    second_id = report.report_id;
    emergency = false;
    test_defer_work = true;
    assert(diag_report_save(DIAG_REPORT_OTA) == 0);
    assert(diag_report_save(DIAG_REPORT_OTA) == -EBUSY);
    assert(diag_report_reset_history() == -EBUSY);
    assert(diag_report_copy(&report) && report.report_id == second_id);
    report_save_handler(&report_save_work);
    test_defer_work = false;
    assert(diag_report_copy(&report) && report.report_id != second_id);
    second_id = report.report_id;
    assert(diag_report_confirm(first_id) == -ENOENT);
    fail_delete = true;
    assert(diag_report_confirm(second_id) == -EIO && diag_report_available());
    assert(diag_report_reset_history() == -EIO);
    diag_range_t range;
    diag_get_range(&range);
    assert(range.next > 1);
    fail_delete = false;
    assert(diag_report_reset_history() == 0);
    diag_get_range(&range);
    assert(range.first == 1 && range.next == 1 && !diag_report_available());
    diag_report_clear_ram();
    assert(!flash_valid);
    return 0;
}
