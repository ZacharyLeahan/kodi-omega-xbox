// SPDX-License-Identifier: MIT
// Deterministic preemption test with XODK mutex implementation extracted by
// check.py. See XODK-LICENSE.txt for the source notices. No SDK kernel calls.
#include <cassert>
#include <cstdint>
#include <cstdio>
using LONG = int32_t;
struct WaitBlock
{
    bool event = false;
};
struct WaitQueue
{
    bool locked = false;
    WaitBlock *waiter = nullptr;
};
struct Mutex
{
    LONG held = 0;
    WaitQueue queue;
};
using __libcpp_mutex_t = Mutex;
Mutex *MutexOf(__libcpp_mutex_t *m)
{
    return m;
}
template <class Api> struct Scheduler
{
    Mutex m{};
    bool releaseOwner = false;
    bool inCompetitor = false, afterRetry = false, asTry = false;
    bool fastSuccess = false, fastOwns = false, woken = false;
    Api &api()
    {
        return static_cast<Api &>(*this);
    }
    void LockQueue(WaitQueue *q)
    {
        if (releaseOwner)
        {
            // S already failed its initial CAS. Preempt before taking the
            // queue lock so original owner O can now release the mutex.
            releaseOwner = false;
            assert(m.held == 1);
            api().__libcpp_mutex_unlock(&m);
            assert(m.held == 0);
        }
        // Contending F can never enter this queue lock in the test. When
        // S wins the retry first, model only a competing trylock failure.
        assert(!q->locked && !inCompetitor);
        q->locked = true;
    }
    void UnlockQueue(WaitQueue *q)
    {
        assert(q->locked);
        q->locked = false;
    }
    WaitBlock *Dequeue(WaitQueue *q)
    {
        assert(q->locked);
        auto *w = q->waiter;
        q->waiter = nullptr;
        return w;
    }
    void Enqueue(WaitQueue *q, WaitBlock *w)
    {
        assert(q->locked && q->waiter == nullptr);
        q->waiter = w;
    }
    void KeSetEvent(bool *w, int, bool)
    {
        *w = true;
    }
    static constexpr bool FALSE = false;
    bool WaitFor(WaitBlock *w, void *)
    {
        // S waits. F now unlocks and hands ownership to S through its event.
        assert(fastOwns && m.held == 1 && !m.queue.locked);
        fastOwns = false;
        api().__libcpp_mutex_unlock(&m);
        assert(w->event && m.held == 1 && m.queue.waiter == nullptr);
        woken = true;
        return true;
    }
    void Compete()
    {
        // F runs while S still owns the queue lock, but fast paths both
        // ignore that lock. Use the extracted SDK routines, no synthetic
        // store to the held bit. Execution is sequential, never a host race.
        assert(m.queue.locked && !inCompetitor);
        inCompetitor = true;
        fastSuccess = asTry ? api().__libcpp_mutex_trylock(&m) : api().__libcpp_mutex_lock(&m) == 0;
        fastOwns = fastSuccess;
        inCompetitor = false;
    }
    void run(bool expectCollision, bool tryInstead, bool after)
    {
        afterRetry = after;
        asTry = tryInstead;
        assert(api().__libcpp_mutex_lock(&m) == 0); // O acquires
        assert(m.held == 1);
        releaseOwner = true;
        assert(api().__libcpp_mutex_lock(&m) == 0); // S enters slow path
        const bool both = fastOwns;
        assert(m.held == 1 && !m.queue.locked && !m.queue.waiter);
        assert(!releaseOwner && both == expectCollision);
        assert(fastSuccess == !after && woken == (!after && !expectCollision));
        std::printf("%-8s competitor=%-7s %s fast-acquired=%d queued-handoff=%d simultaneous-owners=%d\n",
                    expectCollision ? "baseline" : "retry", asTry ? "trylock" : "lock", after ? "after " : "before",
                    fastSuccess, woken, both ? 2 : 1);
        if (!both)
        {
            api().__libcpp_mutex_unlock(&m);
            assert(m.held == 0);
        }
    }
};
struct Before : Scheduler<Before>
{
#include "mutex-before.inc"
};
struct After : Scheduler<After>
{
#include "mutex-after.inc"
};
int main()
{
    Before{}.run(true, false, false);
    Before{}.run(true, true, false);
    After{}.run(false, false, false);
    After{}.run(false, true, false);
    After{}.run(false, true, true);
    std::puts("PASS deterministic scheduler only. No claim of console incidence.");
}
