// SPDX-License-Identifier: MIT
// Omega benchmark modification to SDL. Count active stream short reads before
// the SDL device mixer fills missing frames with silence. No device access.
static const void *omega_watched;
static unsigned omega_requested, omega_short, omega_missing, omega_errors, omega_rate;
void omega_audio_watch(const void *stream)
{
    __atomic_store_n(&omega_watched, stream, __ATOMIC_RELAXED);
}
#define OMEGA_READER(name, value) \
    unsigned name(void) { return __atomic_load_n(&(value), __ATOMIC_RELAXED); }
OMEGA_READER(omega_audio_requested_frames, omega_requested)
OMEGA_READER(omega_audio_short_reads, omega_short)
OMEGA_READER(omega_audio_missing_frames, omega_missing)
OMEGA_READER(omega_audio_read_errors, omega_errors)
OMEGA_READER(omega_audio_stream_rate, omega_rate)
#undef OMEGA_READER
static void omega_read_result(const void *stream, int request, int got, unsigned frame_size, unsigned hz)
{
    if (__atomic_load_n(&omega_watched, __ATOMIC_RELAXED) != stream || !frame_size)
        return;
    __atomic_store_n(&omega_rate, hz, __ATOMIC_RELAXED);
    __atomic_fetch_add(&omega_requested, (unsigned)request / frame_size, __ATOMIC_RELAXED);
    if (got < 0) {
        __atomic_fetch_add(&omega_errors, 1u, __ATOMIC_RELAXED);
    } else if (got < request) {
        __atomic_fetch_add(&omega_short, 1u, __ATOMIC_RELAXED);
        __atomic_fetch_add(&omega_missing, (unsigned)(request - got) / frame_size, __ATOMIC_RELAXED);
    }
}
