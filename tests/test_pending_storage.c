#define _GNU_SOURCE
#define FLASH_MEMORY_H
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include "emergency_phase.h"

#define SIZE_APP_ID 16
#define JOYA_NAME_MAX_LEN 31
#define JOYA_ADV_NAME_DEFAULT "Joya"
#define SETTINGS_STATIC_HANDLER_DEFINE(...)

typedef int (*settings_read_cb)(void *, void *, size_t);
static int settings_subsys_init(void);
static int settings_load(void);
static int settings_save_one(const char *key, const void *data, size_t len);
static int settings_delete(const char *key);
static bool settings_name_steq(const char *name, const char *key,
                               const char **next);
bool is_app_id_empty(void);

#include "../firmware/src/flash_memory.c"

typedef struct {
    const char *key;
    uint8_t data[32];
    size_t len;
    bool valid;
} fake_setting_t;

static fake_setting_t settings[] = {
    {.key = "joya/app_id"},
    {.key = "joya/emergency"},
    {.key = "joya/routine"},
    {.key = "joya/routine_event"},
    {.key = "joya/name"},
};
static int writes;
static int legacy_reads;

void diagnostics_report_error(diagnostics_error_t error) { (void)error; }

static fake_setting_t *find_setting(const char *key)
{
    for (size_t i = 0; i < sizeof(settings) / sizeof(settings[0]); i++) {
        if (strcmp(settings[i].key, key) == 0) {
            return &settings[i];
        }
    }
    return NULL;
}

static int settings_subsys_init(void) { return 0; }

static int fake_read(void *arg, void *buf, size_t len)
{
    fake_setting_t *s = arg;
    if (strcmp(s->key, "joya/routine") == 0) {
        legacy_reads++;
    }
    memcpy(buf, s->data, len);
    return (int)len;
}

static bool settings_name_steq(const char *name, const char *key,
                               const char **next)
{
    if (strcmp(name, key) != 0) {
        return false;
    }
    *next = NULL;
    return true;
}

static int settings_load(void)
{
    for (size_t i = 0; i < sizeof(settings) / sizeof(settings[0]); i++) {
        if (settings[i].valid) {
            int rc = app_settings_set(settings[i].key + 5, settings[i].len,
                                      fake_read, &settings[i]);
            if (rc != 0) {
                return rc;
            }
        }
    }
    return 0;
}

static int settings_save_one(const char *key, const void *data, size_t len)
{
    fake_setting_t *s = find_setting(key);
    assert(s && len <= sizeof(s->data));
    memcpy(s->data, data, len);
    s->len = len;
    s->valid = true;
    writes++;
    return 0;
}

static int settings_delete(const char *key)
{
    fake_setting_t *s = find_setting(key);
    assert(s);
    s->valid = false;
    writes++;
    return 0;
}

int main(void)
{
    const uint8_t app_id[SIZE_APP_ID] = {1};
    fake_setting_t *legacy = find_setting("joya/routine");
    legacy->data[0] = 2;
    legacy->len = 1; /* Older firmware may have stored either record length. */
    legacy->valid = true;

    assert(storage_init() == 0);
    assert(writes == 0 && legacy_reads == 0 && legacy->valid);
    legacy->len = 1 + SIZE_APP_ID;
    assert(storage_init() == 0);
    assert(writes == 0 && legacy_reads == 0);
    assert(is_app_id_empty());
    assert(storage_save_app_id(app_id) == 0);
    assert(storage_save_emergency_phase(EMERGENCY_PENDING_ACK) == 0);
    assert(storage_init() == 0);
    assert(memcmp(storage_get_app_id(), app_id, SIZE_APP_ID) == 0);
    assert(storage_get_emergency_phase() == EMERGENCY_PENDING_ACK);
    assert(is_in_emergency());
    assert(legacy_reads == 0);

    int after_boot = writes;
    assert(storage_init() == 0);
    assert(writes == after_boot); /* No routine cleanup on every boot. */
    assert(storage_save_emergency_phase(EMERGENCY_ACKED) == 0);
    assert(storage_init() == 0);
    assert(storage_get_emergency_phase() == EMERGENCY_ACKED);
    assert(storage_save_emergency_phase(EMERGENCY_NONE) == 0);
    assert(storage_init() == 0);
    assert(!is_in_emergency());
    assert(legacy->valid); /* STOP does not rewrite the obsolete record. */

    assert(storage_save_pending_routine_event(true) == 0);
    assert(storage_get_pending_routine_event());
    assert(storage_init() == 0);
    assert(storage_get_pending_routine_event());
    assert(storage_save_pending_routine_event(false) == 0);
    assert(storage_init() == 0);
    assert(!storage_get_pending_routine_event());
    assert(storage_factory_reset() == 0);
    assert(!legacy->valid);
    assert(storage_init() == 0);
    assert(is_app_id_empty() && !is_in_emergency());
    return 0;
}
