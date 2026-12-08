#ifndef TEST_ZEPHYR_KERNEL_H
#define TEST_ZEPHYR_KERNEL_H
#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
struct k_spinlock { int unused; };
struct k_mutex { int unused; };
#define K_MUTEX_DEFINE(name) struct k_mutex name
#define K_FOREVER 0
#define K_NO_WAIT 0
#define K_MSEC(ms) (ms)
#define ARG_UNUSED(x) (void)(x)
struct k_sem { unsigned count; };
#define K_SEM_DEFINE(name, initial, limit) struct k_sem name = { initial }
static inline int k_sem_take(struct k_sem *sem, int timeout)
{ (void)timeout; if (!sem->count) return -1; --sem->count; return 0; }
static inline void k_sem_give(struct k_sem *sem) { ++sem->count; }
static inline void k_sem_reset(struct k_sem *sem) { sem->count = 0; }
struct k_work { void (*handler)(struct k_work *); };
struct k_work_delayable { struct k_work work; };
struct k_work_q { int unused; };
static bool test_defer_work;
#define K_WORK_DEFINE(name, fn) struct k_work name = { fn }
#define K_WORK_DELAYABLE_DEFINE(name, fn) struct k_work_delayable name = { { fn } }
#define K_SECONDS(seconds) ((seconds) * 1000)
static inline int k_work_reschedule(struct k_work_delayable *work, int delay)
{ (void)work; (void)delay; return 0; }
#define K_THREAD_STACK_DEFINE(name, size) char name[size]
#define K_THREAD_STACK_SIZEOF(name) sizeof(name)
static inline void k_work_queue_start(struct k_work_q *queue, char *stack,
                                      size_t size, int priority, void *config)
{ (void)queue; (void)stack; (void)size; (void)priority; (void)config; }
static inline int k_work_submit_to_queue(struct k_work_q *queue, struct k_work *work)
{ (void)queue; if (!test_defer_work) work->handler(work); return 1; }
static inline int k_mutex_lock(struct k_mutex *mutex, int timeout)
{ (void)mutex; (void)timeout; return 0; }
static inline void k_mutex_unlock(struct k_mutex *mutex)
{ (void)mutex; }
typedef unsigned int k_spinlock_key_t;
static inline k_spinlock_key_t k_spin_lock(struct k_spinlock *lock)
{ (void)lock; return 0; }
static inline void k_spin_unlock(struct k_spinlock *lock, k_spinlock_key_t key)
{ (void)lock; (void)key; }
uint32_t k_uptime_get_32(void);
#endif
