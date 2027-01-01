// SPDX-License-Identifier: MIT
// Optional Omega benchmark counters. Each getter is independent of device lifetime.
// Only application code samples these values. The driver never calls back into it.
namespace omega_sdl_stats {
constexpr auto order = std::memory_order_relaxed;
static_assert(std::atomic<unsigned>::is_always_lock_free && std::atomic<int>::is_always_lock_free);
struct alignas(32) Stats {
    std::atomic<unsigned> underruns{0}, dropped{0}, buffers{0}, frames{0}, opens{0};
    std::atomic<unsigned> hz{0}, chunkFrames{0};
    std::atomic<int> currentMs{-1}, lastMs{-1};
    std::atomic<unsigned> lastFrames{0}, lastTick{0};
};
static constinit Stats totals;
static void opened(unsigned hz, unsigned chunk) {
    totals.hz.store(hz, order);
    totals.chunkFrames.store(chunk, order);
    totals.currentMs.store(0, order);
    totals.opens.fetch_add(1, order);
}
static void closed() { totals.currentMs.store(-1, order); }
static void queued(unsigned frames, int ms, unsigned tick) {
    totals.lastFrames.store(frames, order);
    totals.lastMs.store(ms, order);
    totals.currentMs.store(ms, order);
    totals.lastTick.store(tick, order);
}
static void wrote(unsigned frames) {
    totals.buffers.fetch_add(1, order);
    totals.frames.fetch_add(frames, order);
}
static void dry() { totals.underruns.fetch_add(1, order); }
static void drop() { totals.dropped.fetch_add(1, order); }
} // namespace omega_sdl_stats

#define OMEGA_COUNTER(type, name, member) \
    extern "C" type name(void) { return omega_sdl_stats::totals.member.load(omega_sdl_stats::order); }
OMEGA_COUNTER(unsigned, omega_underruns, underruns)
OMEGA_COUNTER(unsigned, omega_audio_drops, dropped)
OMEGA_COUNTER(unsigned, omega_audio_buffers, buffers)
OMEGA_COUNTER(unsigned, omega_audio_frames, frames)
OMEGA_COUNTER(unsigned, omega_audio_opens, opens)
OMEGA_COUNTER(unsigned, omega_audio_hz, hz)
OMEGA_COUNTER(unsigned, omega_audio_chunk_frames, chunkFrames)
OMEGA_COUNTER(int, omega_audio_buffered_ms, currentMs)
OMEGA_COUNTER(int, omega_audio_last_buffered_ms, lastMs)
OMEGA_COUNTER(unsigned, omega_audio_buffered_frames, lastFrames)
OMEGA_COUNTER(unsigned, omega_audio_lead_tick_ms, lastTick)
#undef OMEGA_COUNTER
