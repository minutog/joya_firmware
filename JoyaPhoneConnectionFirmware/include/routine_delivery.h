#ifndef ROUTINE_DELIVERY_H
#define ROUTINE_DELIVERY_H

#include <stdbool.h>

/* A single unconfirmed button event; retransmissions belong to this event. */
typedef struct {
    bool pending;
    bool sent_on_connection;
} routine_delivery_t;

static inline bool routine_delivery_press(routine_delivery_t *routine)
{
    if (routine->pending) {
        return false; /* The one-byte protocol cannot queue distinct events. */
    }
    routine->pending = true;
    routine->sent_on_connection = false;
    return true;
}

static inline void routine_delivery_disconnect(routine_delivery_t *routine)
{
    routine->sent_on_connection = false;
}

static inline void routine_delivery_sent(routine_delivery_t *routine)
{
    routine->sent_on_connection = true;
}

static inline bool routine_delivery_ack(routine_delivery_t *routine)
{
    if (!routine->pending || !routine->sent_on_connection) {
        return false;
    }
    routine->pending = false;
    routine->sent_on_connection = false;
    return true;
}

static inline void routine_delivery_clear(routine_delivery_t *routine)
{
    routine->pending = false;
    routine->sent_on_connection = false;
}

#endif
