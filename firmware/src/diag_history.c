#include "diag_history.h"
#include <errno.h>
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/random/random.h>

#define RETRY_SUMMARY_MS 60000u
static diag_record_t records[CONFIG_JOYA_DIAG_CAPACITY];
static struct k_spinlock lock;
static uint32_t next_seq = 1, first_seq = 1, overwritten, boot_id;
static uint16_t battery_mv = DIAG_BATTERY_UNKNOWN;
static uint8_t fsm_state = DIAG_STATE_UNKNOWN, context;
typedef struct {
    bool active;
    uint8_t command;
    int result;
    uint32_t pending, last_summary;
} retry_state_t;
static retry_state_t retry[DIAG_RETRY_STREAM_COUNT];

static void append_at(uint16_t id, uint16_t a16, uint32_t a32, uint32_t uptime)
{
    diag_record_t rec = {
        .seq = next_seq, .uptime_ms = uptime, .event_id = id,
        .battery_mv = battery_mv, .fsm_state = fsm_state,
        .context = context, .arg16 = a16, .arg32 = a32,
    };
    records[(next_seq - 1u) % CONFIG_JOYA_DIAG_CAPACITY] = rec;
    next_seq++;
    if (next_seq - first_seq > CONFIG_JOYA_DIAG_CAPACITY) {
        first_seq++;
        overwritten++;
    }
}

static void append(uint16_t id, uint16_t a16, uint32_t a32)
{
    append_at(id, a16, a32, k_uptime_get_32());
}

void diag_history_init(uint32_t resetreas, uint32_t version)
{
    /* Random per boot; persistence is intentionally deferred. */
    boot_id = sys_rand32_get();
    if (boot_id == 0) boot_id = 1;
    diag_record(DIAG_EV_BOOT, 0, version);
    diag_record(DIAG_EV_RESET_CAUSE, 0, resetreas);
}

void diag_record(uint16_t id, uint16_t a16, uint32_t a32)
{
    k_spinlock_key_t key = k_spin_lock(&lock);
    append(id, a16, a32);
    k_spin_unlock(&lock, key);
}

void diag_record_at(uint16_t id, uint16_t a16, uint32_t a32, uint32_t uptime)
{
    k_spinlock_key_t key = k_spin_lock(&lock);
    append_at(id, a16, a32, uptime);
    k_spin_unlock(&lock, key);
}

void diag_set_snapshot(uint8_t state, uint8_t flags)
{
    k_spinlock_key_t key = k_spin_lock(&lock);
    fsm_state = state;
    context = flags;
    k_spin_unlock(&lock, key);
}

void diag_set_battery_mv(uint16_t mv)
{
    k_spinlock_key_t key = k_spin_lock(&lock);
    battery_mv = mv;
    k_spin_unlock(&lock, key);
}

uint32_t diag_boot_id(void)
{
    k_spinlock_key_t key = k_spin_lock(&lock);
    uint32_t id = boot_id;
    k_spin_unlock(&lock, key);
    return id;
}

void diag_history_reset(void)
{
    uint32_t new_id = sys_rand32_get();
    k_spinlock_key_t key = k_spin_lock(&lock);
    if (new_id == 0 || new_id == boot_id) {
        new_id = boot_id + 1u;
        if (new_id == 0) new_id = 1;
    }
    memset(records, 0, sizeof(records));
    memset(retry, 0, sizeof(retry));
    first_seq = next_seq = 1;
    overwritten = 0;
    boot_id = new_id;
    k_spin_unlock(&lock, key);
}

size_t diag_snapshot_recent(diag_record_t *out, size_t capacity, uint32_t *id)
{
    if (!out || !id) return 0;
    k_spinlock_key_t key = k_spin_lock(&lock);
    uint32_t count = next_seq - first_seq;
    if (count > capacity) count = capacity;
    uint32_t start = next_seq - count;
    for (uint32_t i = 0; i < count; ++i) {
        out[i] = records[(start + i - 1u) % CONFIG_JOYA_DIAG_CAPACITY];
    }
    *id = boot_id;
    k_spin_unlock(&lock, key);
    return count;
}

void diag_get_range(diag_range_t *out)
{
    k_spinlock_key_t key = k_spin_lock(&lock);
    *out = (diag_range_t){first_seq, next_seq, overwritten};
    k_spin_unlock(&lock, key);
}

int diag_read(uint32_t seq, diag_record_t *out)
{
    if (!out) return -EINVAL;
    k_spinlock_key_t key = k_spin_lock(&lock);
    int ret = seq < first_seq ? -ERANGE : seq >= next_seq ? -ENOENT : 0;
    if (!ret) *out = records[(seq - 1u) % CONFIG_JOYA_DIAG_CAPACITY];
    k_spin_unlock(&lock, key);
    return ret;
}

size_t diag_read_many(uint32_t from, diag_record_t *out, size_t capacity,
                      uint32_t *next)
{
    if (!next || (!out && capacity)) return 0;
    uint32_t seq = from;
    size_t n = 0;
    k_spinlock_key_t key = k_spin_lock(&lock);
    do {
        if (seq < first_seq) {
            /* A gap is visible to the caller via the returned next sequence. */
            seq = first_seq;
            break;
        }
        if (seq >= next_seq || n == capacity) {
            break;
        }
        out[n++] = records[(seq++ - 1u) % CONFIG_JOYA_DIAG_CAPACITY];
    } while (true);
    *next = seq;
    k_spin_unlock(&lock, key);
    return n;
}

void diag_discard_through(uint32_t seq)
{
    k_spinlock_key_t key = k_spin_lock(&lock);
    if (seq >= first_seq) first_seq = seq >= next_seq ? next_seq : seq + 1u;
    k_spin_unlock(&lock, key);
}

void diag_retry_attempt(enum diag_retry_stream stream, uint8_t command, int result)
{
    if ((unsigned)stream >= DIAG_RETRY_STREAM_COUNT) return;
    k_spinlock_key_t key = k_spin_lock(&lock);
    retry_state_t *r = &retry[stream];
    uint32_t now = k_uptime_get_32();
    uint16_t tag = ((uint16_t)stream << 8) | command;
    if (!r->active || r->command != command) {
        if (r->active) {
            if (r->pending) append(DIAG_EV_RETRY_SUMMARY,
                                   ((uint16_t)stream << 8) | r->command, r->pending);
            append(DIAG_EV_RETRY_END, ((uint16_t)stream << 8) | r->command,
                   DIAG_END_STATE);
        }
        *r = (retry_state_t){ .active = true, .command = command,
                            .result = result, .last_summary = now };
        append(DIAG_EV_RETRY_FIRST, tag, (uint32_t)result);
    } else {
        r->pending++;
        if (result != r->result) {
            if (r->pending > 1) append(DIAG_EV_RETRY_SUMMARY, tag, r->pending - 1);
            append(DIAG_EV_RETRY_CHANGE, tag, (uint32_t)result);
            r->pending = 0;
            r->result = result;
            r->last_summary = now;
        } else if ((uint32_t)(now - r->last_summary) >= RETRY_SUMMARY_MS) {
            append(DIAG_EV_RETRY_SUMMARY, tag, r->pending);
            r->pending = 0;
            r->last_summary = now;
        }
    }
    k_spin_unlock(&lock, key);
}

void diag_retry_end(enum diag_retry_stream stream, enum diag_retry_end reason)
{
    if ((unsigned)stream >= DIAG_RETRY_STREAM_COUNT) return;
    k_spinlock_key_t key = k_spin_lock(&lock);
    retry_state_t *r = &retry[stream];
    if (r->active) {
        uint16_t tag = ((uint16_t)stream << 8) | r->command;
        if (r->pending) append(DIAG_EV_RETRY_SUMMARY, tag, r->pending);
        append(DIAG_EV_RETRY_END, tag, reason);
        r->active = false;
    }
    k_spin_unlock(&lock, key);
}
