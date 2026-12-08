#ifndef JOYA_DIAG_REPORT_H
#define JOYA_DIAG_REPORT_H
#include "diag_history.h"
#include <stdbool.h>
#include <stdint.h>

#define DIAG_REPORT_FORMAT 1u
#define DIAG_REPORT_STORAGE_RECORDS 10u
enum diag_report_reason {
    DIAG_REPORT_SOFTWARE = 1, DIAG_REPORT_OTA = 2,
    DIAG_REPORT_WATCHDOG = 3, DIAG_REPORT_CRITICAL_BATTERY = 4
};

#ifdef CONFIG_JOYA_DIAG_HISTORY
typedef struct {
    uint64_t report_id;
    uint32_t boot_id, uptime_ms, crc32;
    uint8_t version, count, reason, reserved;
    diag_record_t records[DIAG_REPORT_STORAGE_RECORDS];
} diag_report_t;
_Static_assert(offsetof(diag_report_t, records) == 24, "report header must be 24 bytes");
_Static_assert(sizeof(diag_report_t) == 24 + 20 * DIAG_REPORT_STORAGE_RECORDS,
               "report must have no padding");

bool diag_report_available(void);
bool diag_report_copy(diag_report_t *out);
void diag_report_start(void);
int diag_report_save(enum diag_report_reason reason);
int diag_report_save_before_reboot(enum diag_report_reason reason);
int diag_report_confirm(uint64_t id);
int diag_report_reset_history(void);
void diag_report_clear_ram(void);
#else
static inline bool diag_report_available(void) { return false; }
static inline int diag_report_save(enum diag_report_reason reason)
{ (void)reason; return -1; }
static inline int diag_report_save_before_reboot(enum diag_report_reason reason)
{ (void)reason; return -1; }
static inline void diag_report_start(void) {}
static inline void diag_report_clear_ram(void) {}
#endif
#endif
