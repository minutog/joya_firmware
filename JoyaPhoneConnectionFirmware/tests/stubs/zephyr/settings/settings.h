#ifndef TEST_ZEPHYR_SETTINGS_H
#define TEST_ZEPHYR_SETTINGS_H
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
typedef int (*settings_read_cb)(void *, void *, size_t);
static inline bool settings_name_steq(const char *name, const char *key,
                                      const char **next)
{
    size_t len = strlen(key);
    if (strncmp(name, key, len) != 0) return false;
    *next = name[len] == '/' ? name + len + 1 : NULL;
    return name[len] == '\0' || name[len] == '/';
}
#define SETTINGS_STATIC_HANDLER_DEFINE(name, path, a, set, b, c)
int settings_save_one(const char *name, const void *value, size_t len);
int settings_delete(const char *name);
#endif
