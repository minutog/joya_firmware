#ifndef JOYA_DIAG_BLE_H
#define JOYA_DIAG_BLE_H

#include <zephyr/bluetooth/conn.h>

#ifdef CONFIG_JOYA_DIAG_BLE
int diag_ble_enable(struct bt_conn *conn);
void diag_ble_disable(void);
void diag_ble_on_disconnect(struct bt_conn *conn);
#else
static inline int diag_ble_enable(struct bt_conn *conn) { (void)conn; return -1; }
static inline void diag_ble_disable(void) {}
static inline void diag_ble_on_disconnect(struct bt_conn *conn) { (void)conn; }
#endif
#endif
