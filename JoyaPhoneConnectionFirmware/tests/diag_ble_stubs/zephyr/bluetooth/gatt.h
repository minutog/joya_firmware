#ifndef TEST_BLE_GATT_H
#define TEST_BLE_GATT_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
struct bt_conn { int unused; };
struct bt_uuid { int unused; };
struct bt_uuid_128 { struct bt_uuid uuid; };
struct bt_gatt_attr { int unused; };
struct bt_gatt_service { struct bt_gatt_attr *attrs; size_t attr_count; };
struct bt_gatt_notify_params {
    const struct bt_gatt_attr *attr;
    const void *data;
    uint16_t len;
    void (*func)(struct bt_conn *, void *);
    void *user_data;
};
#define BT_UUID_INIT_128(...) { { 0 } }
#define BT_GATT_PRIMARY_SERVICE(uuid) { 0 }
#define BT_GATT_CHARACTERISTIC(...) { 0 }, { 0 }
#define BT_GATT_CCC(...) { 0 }
#define BT_GATT_SERVICE(a) { a, sizeof(a) / sizeof((a)[0]) }
#define BT_GATT_CHRC_READ 1
#define BT_GATT_CHRC_WRITE 2
#define BT_GATT_CHRC_NOTIFY 4
#define BT_GATT_PERM_READ 1
#define BT_GATT_PERM_WRITE 2
#define BT_GATT_PERM_NONE 0
#define BT_GATT_CCC_NOTIFY 1
#define BT_ATT_ERR_AUTHORIZATION 1
#define BT_ATT_ERR_ATTRIBUTE_NOT_FOUND 2
#define BT_ATT_ERR_INVALID_OFFSET 3
#define BT_ATT_ERR_INVALID_ATTRIBUTE_LEN 4
#define BT_ATT_ERR_VALUE_NOT_ALLOWED 5
#define BT_ATT_ERR_UNLIKELY 6
#define BT_GATT_ERR(code) (-(code))
static inline struct bt_conn *bt_conn_ref(struct bt_conn *conn) { return conn; }
static inline void bt_conn_unref(struct bt_conn *conn) { (void)conn; }
static inline bool bt_gatt_is_subscribed(struct bt_conn *conn,
                                        const struct bt_gatt_attr *attr, uint16_t value)
{ (void)conn; (void)attr; (void)value; return true; }
static inline uint16_t bt_gatt_get_mtu(struct bt_conn *conn)
{ (void)conn; return 23; }
static inline int bt_gatt_service_register(struct bt_gatt_service *service)
{ (void)service; return 0; }
static inline int bt_gatt_service_unregister(struct bt_gatt_service *service)
{ (void)service; return 0; }
static inline long bt_gatt_attr_read(struct bt_conn *conn, const struct bt_gatt_attr *attr,
                                     void *buf, uint16_t len, uint16_t offset,
                                     const void *value, uint16_t value_len)
{
    (void)conn; (void)attr;
    if (offset > value_len) return BT_GATT_ERR(BT_ATT_ERR_INVALID_OFFSET);
    size_t count = value_len - offset;
    if (count > len) count = len;
    memcpy(buf, (const uint8_t *)value + offset, count);
    return (long)count;
}
int bt_gatt_notify_cb(struct bt_conn *conn, struct bt_gatt_notify_params *params);
#endif
