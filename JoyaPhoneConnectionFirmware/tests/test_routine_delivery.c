#include "routine_delivery.h"
#include <assert.h>

int main(void)
{
    routine_delivery_t routine = {0};
    assert(!routine_delivery_ack(&routine));
    assert(routine_delivery_press(&routine));
    assert(routine.pending && !routine.sent_on_connection);
    assert(!routine_delivery_ack(&routine)); /* A failed notify cannot be ACKed. */
    routine_delivery_sent(&routine);
    assert(!routine_delivery_press(&routine)); /* One-byte ACK cannot distinguish a second click. */
    assert(routine.pending && routine.sent_on_connection);
    routine_delivery_disconnect(&routine);
    assert(routine.pending && !routine_delivery_ack(&routine));
    routine_delivery_sent(&routine);
    assert(routine_delivery_ack(&routine));
    assert(!routine.pending && !routine_delivery_ack(&routine));
    assert(routine_delivery_press(&routine));
    routine_delivery_clear(&routine); /* Emergency takes priority. */
    assert(!routine.pending);
    return 0;
}
