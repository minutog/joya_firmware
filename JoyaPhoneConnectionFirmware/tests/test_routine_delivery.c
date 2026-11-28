#include "routine_delivery.h"
#include <assert.h>

int main(void)
{
    routine_delivery_t routine = {0};
    assert(routine.state == ROUTINE_OFF);

    routine_delivery_toggle(&routine);
    assert(routine.state == ROUTINE_ON && routine.awaiting_ack);
    assert(!routine_delivery_ack(&routine, 2, 2, false)); /* No send on this link yet. */
    routine_delivery_sent(&routine);
    assert(!routine_delivery_ack(&routine, 3, 2, false)); /* Wrong state. */
    assert(routine.awaiting_ack);

    routine_delivery_toggle(&routine); /* OFF supersedes unconfirmed ON. */
    assert(routine.state == ROUTINE_OFF && !routine.sent_on_connection);
    assert(!routine_delivery_ack(&routine, 2, 3, false)); /* Late ON ACK. */
    routine_delivery_sent(&routine);
    assert(!routine_delivery_ack(&routine, 2, 3, false));
    assert(routine.awaiting_ack);

    routine_delivery_rearm(&routine); /* Disconnect drops link ownership. */
    assert(!routine.sent_on_connection && routine.awaiting_ack);
    assert(!routine_delivery_ack(&routine, 3, 3, false));
    routine_delivery_rearm(&routine); /* Authentication on a new link. */
    routine_delivery_sent(&routine);
    assert(routine_delivery_ack(&routine, 3, 3, false));
    assert(!routine.awaiting_ack);
    assert(!routine_delivery_ack(&routine, 3, 3, false));

    routine_delivery_toggle(&routine);
    routine_delivery_sent(&routine);
    assert(!routine_delivery_ack(&routine, 2, 2, true));
    assert(routine.awaiting_ack); /* Emergency ACK does not confirm routine. */
    routine.state = ROUTINE_OFF;
    routine_delivery_rearm(&routine); /* STOP resynchronizes current state. */
    assert(!routine_delivery_ack(&routine, 3, 3, false));
    routine_delivery_sent(&routine);
    assert(routine_delivery_ack(&routine, 3, 3, false));

    routine_delivery_toggle(&routine);
    routine_delivery_sent(&routine);
    routine_delivery_set(&routine, ROUTINE_OFF, true);
    assert(routine.state == ROUTINE_OFF && !routine.awaiting_ack);
    assert(!routine.sent_on_connection);
    routine_delivery_set(&routine, ROUTINE_OFF, true); /* Idempotent app request. */
    assert(!routine.awaiting_ack);
    assert(!routine_delivery_ack(&routine, 3, 3, false));
    routine_delivery_set(&routine, ROUTINE_ON, false); /* Failed notification. */
    assert(routine.state == ROUTINE_ON && routine.awaiting_ack);
    assert(!routine.sent_on_connection);
    routine_delivery_sent(&routine); /* Existing retry sent the new state. */
    assert(routine_delivery_ack(&routine, 2, 2, false));
    return 0;
}
