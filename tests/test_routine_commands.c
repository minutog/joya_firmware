#define APP_COMM_H
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <sys/types.h>
#include <string.h>

#define SIZE_APP_ID 16
#define BT_ATT_ERR_INVALID_OFFSET 7
#define BT_ATT_ERR_INVALID_ATTRIBUTE_LEN 13
#define BT_ATT_ERR_INSUFFICIENT_RESOURCES 17
#define BT_GATT_ERR(x) (-(x))
struct bt_conn { int unused; };
struct bt_gatt_attr { int unused; };
typedef enum {
    EV_APP_ROUTINE_ACK, EV_APP_BATTERY_DIAGNOSTIC,
    EV_APP_STOP_EMERGENCY, EV_APP_ACK_EMERGENCY, EV_APP_FOLLOW_ME,
    EV_APP_FRIEND_ROUTINE, EV_APP_FRIEND_EMERGENCY, EV_APP_OTA_ENABLE,
    EV_APP_OTA_DISABLE, EV_APP_HAPTIC_DIAGNOSTIC, EV_APP_IDENTIFIER_RECEIVED,
    EV_BLE_CONNECTED, EV_BLE_DISCONNECTED,
    EV_APP_DIAG_HISTORY_ENABLE,
    EV_APP_DIAG_HISTORY_DISABLE
} event_type_t;

enum {
    COMMAND_ROUTINE_ACK = 0x46, COMMAND_STOP_EMERGENCY = 0x42,
    COMMAND_ACK_EMERGENCY = 0x41, COMMAND_FOLLOW_ME = 0x43,
    COMMAND_FRIEND_ROUTINE = 0x45, COMMAND_FRIEND_EMERGENCY = 0x44,
    COMMAND_OTA_ENABLE = 0x70, COMMAND_OTA_DISABLE = 0x71,
    COMMAND_HAPTIC_DIAGNOSTIC = 0x72, COMMAND_BATTERY_DIAGNOSTIC = 0x73,
    COMMAND_DIAG_HISTORY_ENABLE = 0x74,
    COMMAND_DIAG_HISTORY_DISABLE = 0x75
};
static int events;
static event_type_t last_event;
static int add_event_for_conn(event_type_t event, struct bt_conn *conn,
                              const uint8_t *app_id)
{
    (void)conn; (void)app_id;
    last_event = event;
    events++;
    return 0;
}
static int storage_save_app_id(const uint8_t *app_id)
{
    (void)app_id;
    return 0;
}
#include "../firmware/src/app_comm.c"

int main(void)
{
    struct bt_conn conn = {0};
    uint8_t ack = COMMAND_ROUTINE_ACK;
    uint8_t invalid[] = {COMMAND_ROUTINE_ACK, 2};
    uint8_t battery = COMMAND_BATTERY_DIAGNOSTIC;
    assert(on_rx_write_handler(&conn, NULL, &ack, 0, 0, 0) == -13);
    assert(on_rx_write_handler(&conn, NULL, invalid, 2, 0, 0) == -13);
    assert(events == 0);
    assert(on_rx_write_handler(&conn, NULL, &ack, 1, 1, 0) == -7);
    assert(on_rx_write_handler(&conn, NULL, &ack, 1, 0, 0) == 1);
    assert(events == 1 && last_event == EV_APP_ROUTINE_ACK);
    assert(on_rx_write_handler(&conn, NULL, &battery, 1, 0, 0) == 1);
    assert(events == 2 && last_event == EV_APP_BATTERY_DIAGNOSTIC);
    invalid[0] = 0x47;
    assert(on_rx_write_handler(&conn, NULL, invalid, 1, 0, 0) == 1);
    assert(events == 2); /* Removed state setter is ignored. */
    return 0;
}
