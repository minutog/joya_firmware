#ifndef ROUTINE_DELIVERY_H
#define ROUTINE_DELIVERY_H

#include <stdbool.h>
#include <stdint.h>

typedef enum { ROUTINE_OFF, ROUTINE_ON } routine_state_t;

typedef struct {
    routine_state_t state;
    bool awaiting_ack;
    bool sent_on_connection;
} routine_delivery_t;

static inline void routine_delivery_rearm(routine_delivery_t *routine)
{
    routine->awaiting_ack = true;
    routine->sent_on_connection = false;
}

static inline void routine_delivery_toggle(routine_delivery_t *routine)
{
    routine->state = routine->state == ROUTINE_OFF ? ROUTINE_ON : ROUTINE_OFF;
    routine_delivery_rearm(routine);
}

static inline void routine_delivery_sent(routine_delivery_t *routine)
{
    routine->sent_on_connection = true;
}

static inline void routine_delivery_set(routine_delivery_t *routine,
                                        routine_state_t state, bool confirmed)
{
    routine->state = state;
    routine->awaiting_ack = !confirmed;
    routine->sent_on_connection = false;
}

static inline bool routine_delivery_ack(routine_delivery_t *routine,
                                        uint8_t confirmed, uint8_t current,
                                        bool emergency_active)
{
    if (emergency_active || !routine->awaiting_ack ||
        !routine->sent_on_connection ||
        confirmed != current) {
        return false;
    }
    routine->awaiting_ack = false;
    routine->sent_on_connection = false;
    return true;
}

#endif
