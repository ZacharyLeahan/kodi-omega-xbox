// SPDX-License-Identifier: MIT
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
// Process totals, modulo 2^32. Compare unsigned deltas around each playback.
unsigned omega_underruns(void);
unsigned omega_audio_drops(void);
unsigned omega_audio_buffers(void);
unsigned omega_audio_frames(void);
unsigned omega_audio_opens(void);
// Last successful device format, retained on close. Zero before first open.
unsigned omega_audio_hz(void);
unsigned omega_audio_chunk_frames(void);
// Sampled APU voice ring lead. Current is -1 if closed. Last survives close.
int omega_audio_buffered_ms(void);
int omega_audio_last_buffered_ms(void);
unsigned omega_audio_buffered_frames(void);
unsigned omega_audio_lead_tick_ms(void);
#ifdef __cplusplus
}
#endif
