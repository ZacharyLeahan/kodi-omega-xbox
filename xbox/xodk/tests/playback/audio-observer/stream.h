// SPDX-License-Identifier: MIT
#pragma once
#ifdef __cplusplus
extern "C" {
#endif
// Observe exactly one SDL_AudioStream*. Clear the selection with NULL before destruction.
// Cumulative active source reads in device-rate frames, before any mixer padding.
void omega_audio_watch(const void *stream);
unsigned omega_audio_requested_frames(void);
unsigned omega_audio_short_reads(void);
unsigned omega_audio_missing_frames(void);
unsigned omega_audio_read_errors(void);
unsigned omega_audio_stream_rate(void);
#ifdef __cplusplus
}
#endif
