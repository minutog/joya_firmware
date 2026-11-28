#include "app_comm.h"

/**
 * BLE CALLBACKS
 */
ssize_t on_rx_write_handler(struct bt_conn *conn, const struct bt_gatt_attr *attr,
                           const void *buf, uint16_t len, uint16_t offset, uint8_t flags){

    // Note: the protocol expects one complete command per BLE write.
    if (offset != 0) {
        return BT_GATT_ERR(BT_ATT_ERR_INVALID_OFFSET);
    }

    if (len == 0) {
        return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
    }

    const uint8_t *data = buf;
    uint8_t val = data[0];

    event_type_t ev;
    if (val == COMMAND_ROUTINE_ACK) {
        if (len != 2) {
            return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
        }
        if (data[1] != COMMAND_ROUTINE && data[1] != COMMAND_END_ROUTINE) {
            return BT_GATT_ERR(BT_ATT_ERR_VALUE_NOT_ALLOWED);
        }
        ev = data[1] == COMMAND_ROUTINE ? EV_APP_ROUTINE_ACK_ON :
                                          EV_APP_ROUTINE_ACK_OFF;
    } else if (len != 1) {
        return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
    } else if (val == COMMAND_STOP_EMERGENCY) {
        ev = EV_APP_STOP_EMERGENCY;
    } else if (val == COMMAND_ACK_EMERGENCY) {
        ev = EV_APP_ACK_EMERGENCY;
    } else if (val == COMMAND_FOLLOW_ME) {
        ev = EV_APP_FOLLOW_ME;
    } else if (val == COMMAND_FRIEND_ROUTINE) {
        ev = EV_APP_FRIEND_ROUTINE;
    } else if (val == COMMAND_GET_ROUTINE_STATE) {
        ev = EV_APP_GET_ROUTINE_STATE;
    } else if (val == COMMAND_SET_ROUTINE_ON) {
        ev = EV_APP_SET_ROUTINE_ON;
    } else if (val == COMMAND_SET_ROUTINE_OFF) {
        ev = EV_APP_SET_ROUTINE_OFF;
    } else if (val == COMMAND_FRIEND_EMERGENCY) {
        ev = EV_APP_FRIEND_EMERGENCY;
    } else if (val == COMMAND_OTA_ENABLE) {
        ev = EV_APP_OTA_ENABLE;
    } else if (val == COMMAND_OTA_DISABLE) {
        ev = EV_APP_OTA_DISABLE;
    } else if (val == COMMAND_HAPTIC_DIAGNOSTIC) {
        ev = EV_APP_HAPTIC_DIAGNOSTIC;
    } else {
        return len;
    }
    if (add_event_for_conn(ev, conn, NULL) != 0) {
        return BT_GATT_ERR(BT_ATT_ERR_INSUFFICIENT_RESOURCES);
    }
    
    return len;
}

ssize_t on_rx_auth_write_handler(struct bt_conn *conn, const struct bt_gatt_attr *attr, const void *buf, uint16_t len, uint16_t offset, uint8_t flags)
{
    // Note: APP_ID must be sent in a single BLE write; fragmented writes are not supported.
    if (offset != 0) {
        return BT_GATT_ERR(BT_ATT_ERR_INVALID_OFFSET);
    }
    if (len != SIZE_APP_ID) {
        return BT_GATT_ERR(BT_ATT_ERR_INVALID_ATTRIBUTE_LEN);
    }

    if (add_event_for_conn(EV_APP_IDENTIFIER_RECEIVED, conn, buf) != 0) {
        return BT_GATT_ERR(BT_ATT_ERR_INSUFFICIENT_RESOURCES);
    }
    
    return len;
}

void on_connected_handler(struct bt_conn *conn, uint8_t err) {
    event_type_t ev = EV_BLE_CONNECTED;
    add_event_for_conn(ev, conn, NULL);
}
    
void on_disconnected_handler(struct bt_conn *conn, uint8_t reason) {
    event_type_t ev = EV_BLE_DISCONNECTED;
    add_event_for_conn(ev, conn, NULL);
}

int check_app_id(const uint8_t *received_app_id, const uint8_t *app_id) {
    return memcmp(received_app_id, app_id, SIZE_APP_ID);
}

int save_received_app_id(const uint8_t *received_app_id){
    int ret = storage_save_app_id(received_app_id);
    if (ret != 0) {
        // LOG: Failed to save received APP_ID - continuing without saving
    }
    return ret;
}
