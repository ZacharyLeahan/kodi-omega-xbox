# Optional Xbox audio benchmark counters

These probes separate two events that can sound similar on the console. XODK can let its APU voice ring run dry. SDL can also feed the hardware driver a full buffer after filling missing stream samples with silence. Use a separate release build without either probe for clean playback acceptance.

## Build and verify

Use Python 3.9+, XODK 0.1.16-BETA source and binary package, the corresponding LLVM toolchain, SDL sources and a host C++20 compiler. The source checkout includes SDL as a submodule. Omit `--sdl` if the submodule is initialized. The tools read source files directly and never modify the SDK, libraries or application.

```sh
python3 check.py --sdk "$XODK_SRC" --sdl "$SDL_SRC" --cxx g++
python3 build.py --sdk "$XODK_SRC" --prefix "$XODK_BIN" --sdl "$SDL_SRC" --llvm "$LLVM_BIN" --out ./objects
```

`XODK_BIN` contains `lib/libxodk.a` and `include`. `LLVM_BIN` contains `clang`, `clang++`, `llvm-ar` and `llvm-nm`. The build first recompiles each original source and matches the i686 code sections against the shipped archive. A mismatch fails the build. Each instrumented object is checked for unexpected external symbols. The optional `--driver-only` switch builds only the XODK driver.

Use each object **before the first occurrence** of `libxodk.a` on the link line. Leave all archives in place. Omit a probe and its calls to disable it. Avoid whole-archive loading of the same members.

| Object | Replaced member | Interface | Matched original code |
| --- | --- | --- | --- |
| `audio-after.obj` | `sdl_audio.cpp.o` | [counters.h](counters.h) | 7 sections, 2699 bytes |
| `stream-after.obj` | `SDL_audio.c.o` | [stream.h](stream.h) | 97 sections, 15964 bytes |

The host test extracts the actual driver wait, ring recovery, buffer copy and SDL mixer paths. It advances a simulated cursor and clock and provides synthetic data. It covers driver starvation, the stalled-voice timeout, short writes, reopen, paused streams, simple copy, multi-stream mixing, silence fill and read errors. It gives no evidence of real playback or performance.

## Sampling

Read counters at the start and end of a defined steady playback interval. Use unsigned subtraction so totals can wrap. Keep seeking, prefill and end-of-stream padding separate. At stop, collect the mixer snapshot before destroying the stream and sample the device totals after teardown. Keep both endpoints away from unrelated menu sounds when possible.

- `omega_underruns()` counts XODK's `RecoverFromUnderrun` calls. The APU reached an unwritten chunk and XODK silenced its ring. The driver observes the offset modulo four chunks. A gap lasting whole ring revolutions can be missed.
- `omega_audio_drops()` counts decisions to discard a buffer after the playing chunk stood still for more than 200 ms. These events are separate from underruns.
- `omega_audio_buffers()` and `omega_audio_frames()` count successful device writes and their frame counts. SDL may already have filled part of a write with silence. `omega_audio_opens()` counts successful physical audio device opens. Device totals cover every SDL stream and survive close.
- `omega_audio_hz()` and `omega_audio_chunk_frames()` retain the latest device format. `omega_audio_buffered_ms()` gives XODK's last sampled ring lead in whole milliseconds, or -1 when closed. `omega_audio_last_buffered_ms()`, `omega_audio_buffered_frames()` and `omega_audio_lead_tick_ms()` retain the latest sampled values and 32-bit kernel tick across close. The estimate uses the same two voice-offset reads as XODK's profiler. It may be stale or cross a chunk boundary. It excludes SDL's application queue and the downstream AC97, HDMI or display pipeline. Do not use it as proof of end-to-end A/V synchronization.
- Call `omega_audio_watch(stream)` with the selected `SDL_AudioStream*` at the measurement boundary. Clear with `omega_audio_watch(nullptr)` before destruction. The mixer counts only active reads for that pointer. It skips paused streams and unselected menu sounds. Counters persist across selection changes. `omega_audio_requested_frames()`, `omega_audio_missing_frames()` and `omega_audio_stream_rate()` refer to **device-rate sample frames**, with every channel counted together. `omega_audio_short_reads()` counts partial or empty reads. `omega_audio_read_errors()` records negative results separately. A failed read contributes to requested frames and read errors, with no estimate of missing frames. Sum intervals separately if the device rate changes.

All getters are independent atomic loads. Calls that race a mixer callback may observe adjacent samples. The optional probe adds no per-frame logging or additional APU reads. It replaces the two hot fault prints and the original underrun profiler marker with counters. Existing device-open and device-close diagnostics remain. Compare the same workload with and without instrumentation before interpreting throughput.

## Sources and licenses

- [XODK audio backend](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/engines/sdl3/audio/sdl_audio.cpp), copyright 2025-2026 Ryan Wendland and 2026 XODK contributors, MIT. See [XODK notices](XODK-LICENSE.txt) and [SDL backend notices](sdl_backends.txt).
- [SDL 3.4.20 mixer](https://github.com/libsdl-org/SDL/blob/f00dc919ca35b9756316e86c4777392de442f9b2/src/audio/SDL_audio.c#L1188-L1314), copyright 1997-2026 Sam Lantinga, [zlib license](SDL-LICENSE.txt). The generated mixer is explicitly marked as modified for Omega.
- The probe helpers are MIT licensed. The generated translation units retain their original notices.
