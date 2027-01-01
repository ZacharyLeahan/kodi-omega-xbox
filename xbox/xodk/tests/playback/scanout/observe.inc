// SPDX-License-Identifier: MIT
// Optional observer for XODK's single GPU queue. Include inside xodk::graphics::gpu.
namespace {
struct alignas(8) OmegaShown
{
    unsigned serial;
    unsigned blank;
};
static_assert(sizeof(OmegaShown) == 8 && __atomic_always_lock_free(4, nullptr));
constexpr unsigned omegaCapacity = 65536;
alignas(64) OmegaShown omegaShown[omegaCapacity];
// Interrupt owns this ticket until the deferred handler consumes it. The GPU
// interrupt is masked during deferred processing on this single-CPU target.
volatile unsigned omegaTicket;
volatile unsigned omegaBlank;
volatile int omegaSlot;
volatile int omegaIndex;

inline __attribute__((always_inline)) void OmegaSelected(int slot)
{
    // Only invoked immediately AFTER the real write to PCRTC_START. A flip can
    // precede the producer's increment of framesFinished, so use FIFO order.
    omegaSlot = slot;
    omegaIndex = driver.queuedIndex[slot];
    omegaBlank = driver.verticalBlankCount + 1u;
    omegaTicket = driver.framesShown + 1u;
}

inline __attribute__((always_inline)) void OmegaConsumed(int slot)
{
    const unsigned id = driver.framesShown;
    const unsigned blank = driver.verticalBlankCount;
    auto& entry = omegaShown[id & (omegaCapacity - 1u)];
    // A polled vertical blank, debug screen or mismatched ticket is unobserved.
    // Invalidate the previous occupant even for those cases.
    __atomic_store_n(&entry.serial, 0u, __ATOMIC_RELAXED);
    if (id && omegaTicket == id && omegaBlank == blank &&
        omegaSlot == slot && omegaIndex == driver.frontIndex) {
        __atomic_store_n(&entry.blank, blank, __ATOMIC_RELEASE);
        __atomic_store_n(&entry.serial, id, __ATOMIC_RELEASE);
    }
    omegaTicket = 0;
}
} // namespace

extern "C" unsigned omega_next_frame()
{
    if (!driver.running || driver.framebufferCount <= 1)
        return 0;
    return driver.framesFinished + 1u;
}

extern "C" unsigned omega_frame_vblank(unsigned serial)
{
    if (!serial || !driver.running || driver.framebufferCount <= 1 ||
        driver.framesShown - serial >= omegaCapacity)
        return 0;
    const auto& entry = omegaShown[serial & (omegaCapacity - 1u)];
    if (__atomic_load_n(&entry.serial, __ATOMIC_ACQUIRE) != serial)
        return 0;
    const unsigned blank = __atomic_load_n(&entry.blank, __ATOMIC_ACQUIRE);
    return __atomic_load_n(&entry.serial, __ATOMIC_ACQUIRE) == serial ? blank : 0u;
}
