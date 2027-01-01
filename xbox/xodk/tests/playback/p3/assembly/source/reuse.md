# Single-frame luma prediction reuse trial

This opt-in H.264 experiment retains the completed **unweighted** 8x8 or 16x16 luma prediction. It can serve a later identical put or a rounded average with a new destination. It never admits the result of a destination-dependent average. The original residual additions, weights, deblocking, chroma interpolation and filtering order remain in FFmpeg.

## Hook contract

Use [the shared build instructions](README.md) in a disposable directory. The scalar check includes the generated motion-compensation body.

Replace **only** `cache.o` with `reuse-count.o` for statistics or `reuse.o` for timing. Keep the other fusion objects. Code section SHA-256 values are `9f28a315aada25fe2095f709ee67046eee7abc197635bda55832c898c84317f7` with counters and `5165ee7695fa9ebbf9e95a83466b8cdb2dac0a8123a12e2704c05b9597fe9c63` without counters. The latter adds 3,748 bytes of code to this build. Static data reserves another 35,072 bytes.

```cpp
extern "C" {
void p3_reuse_reset(void);
void p3_reuse_begin(void);
void p3_reuse_end(void);
extern unsigned p3_reuse_hits, p3_reuse_misses, p3_reuse_writes;
extern unsigned p3_reuse_lookups, p3_reuse_evictions, p3_reuse_bytes;
extern unsigned p3_reuse_phase_hits[16], p3_reuse_phase_lookups[16];
}
```

- Use one single-worker H.264 decoder and a single active playback session. These globals have no locks.
- Call `p3_reuse_reset()` when starting each pass and after a decoder reset. It clears counters and disables admission until the next begin.
- Call `p3_reuse_begin()` on **every frame-buffer acquisition**, first thing in `GetRefSurface`, including all fallback cases. Reuse is allowed only between acquisitions within one decoded picture. Allocation can recycle an address, and one compressed packet can emit multiple pictures. Invalidate at the frame allocation boundary. Additional invalidation on packet transitions is safe.
- Call `p3_reuse_end()` at shutdown or before switching to a decoder that does not use the hook. This disables admission without losing counts. Capture statistics before resetting.
- `bytes` is the number of prediction pixels served by hits. It excludes cache writes and all hardware bus traffic. Evictions count a put overwriting another live slot in this epoch. Hits plus misses equal lookups.

## Scope and validity

The 128 direct-mapped slots compare source address, signed pitch, resolved side length, fractional phase and frame epoch. A collision cannot silently match. The source pointer is only used as an integer tag after the lookup. A cached prediction lives in a separate byte array, so residual modification or frame-buffer reuse cannot change it. Width is inferred strictly from the active FFmpeg put or average qpel table identity. An unknown table or the 4x4 table never qualifies. Two non-square halves receive independent lookups.

The default phase mask is 2, 6, 8, 9, 10, 11 and 14. The guard excludes emulated edge buffers, high-bit-depth, field and other complex pictures, non-4:2:0 dispatch, and decoder threading. Use ordinary complete progressive pictures only. This is an experimental diagnostic and has no general concurrency or error-concealment guarantee.

The host test passed 26,912 partition cases with 39,200 luma operations. It covers all phases, both signs of stride, changing alignments and destinations, rectangular splits, epochs, collisions, edge emulation with a repeatedly overwritten scratch address, inactive/complex/threaded bypasses and x87 state. It also forces 8x16 with a height of 16 and 4x8 with a height of 8 to catch incorrect side-length inference.

FFmpeg source in generated files remains under LGPL-2.1-or-later, copyright 2003 Michael Niedermayer and other FFmpeg contributors. `reuse.h` and the generator are under the same license. Retain inherited source notices. Source inputs were prepared by the existing legacy-kernel trial and the prior prefetch patch.
