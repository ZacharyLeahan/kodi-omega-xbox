# Optional three-set NV2A video test

This is an isolated alternative to the one-set XODK experiment. It targets copy fallbacks when a previous direct draw has an unfinished fence. Only the test stage changes. No hardware deployment or SDK changes are part of these commands.

## Reproduce

Use Python 3.11+, MSYS2 MinGW-w64 GCC/G++ with threads for the host test, and a configured Xbox FFmpeg n9.1 source tree containing config.h and libavutil/buffer.c. For the Xbox object use LLVM 21.1.8 and the XODK v0.1.16-BETA Windows SDK. Match the [SDK source revision](https://github.com/kooscode/xodk/tree/95f3df3fa0dda94e9c685883062b5909cacb977c) and [cglm submodule revision](https://github.com/recp/cglm/tree/144d1e7c29b3b0c6dede7917a0476cc95248559c) to the package. Set CGLM_ROOT for a separately checked-out submodule. The build helper checks the library identity because the adapter uses private GL data structures.

Run from this folder in PowerShell. Use local paths to the inputs. Prepare a fresh disposable copy of the generated Omega source root whose xbmc/cores folder contains XboxMP4.h, XboxMP4.cpp and XboxPlanarVideo.h.

~~~powershell
$env:FFMPEG_REF = (Resolve-Path ../ffmpeg-n9.1-xodk).Path
$env:XODK_SDK = (Resolve-Path ../xodk-package/xodk).Path
$env:XODK_SOURCE = (Resolve-Path ../xodk-source).Path
$env:LLVM_BIN = (Resolve-Path ../llvm/bin).Path
python -B build.py host --out ./out
python -B build.py binder --out ./out
python -B stage.py ../stage-ring
$include = (Resolve-Path ./out/surface.cmake).Path
~~~

Pass -DCMAKE_PROJECT_INCLUDE="$include" when configuring the separate test build. Use OMEGA_SURFACE_BASE for an optional project include that provides decoder objects. The same bind.o can be shared with the one-set run, including when combining the test with the fusion kernels. Choose only one binder for the link. An existing reference-layout or direct-surface stage must be regenerated first. Reuse the same ordinary flags, input clip and display mode for each comparison. A fresh unmodified stage without the include restores the original build.

For a matched upload control, run python -B stage.py ../stage-copy --copy-control on another clean stage. It retains the allocation policy and pitches but uses ordinary uploads. A traced stage can report direct, copied, busy and slots. A plain release stage omits these counters. They measure successful submissions. Physical validation needs a separately decoded capture and an analysis of visible image changes.

The portable source files are README.md, LICENSE-XODK.txt, build.py, stage.py, bind.cpp, surface.inc, ring.inc, host.cpp and surface.cmake. Build output and scratch generation scripts are unnecessary.

## Lifetime and limitations

1. The decoder supplies one cached contiguous AVBuffer per supported 8-bit YUV420P picture. The single decoder thread and render thread share an atomically referenced bank. FFmpeg can be configured without its internal pool locks. The renderer acquires a genuine AVBufferRef so the decoder can see outstanding readers. This also preserves ownership through stop, pause, seek, frame cloning and a later bank teardown.
2. Each set owns three borrowed linear L8 texture objects, a reader reference and the fence following its last draw. The picker scans three sets in rotation. A set with an active reader is reusable only when its own nonzero GPU fence has passed. The old reader is retired after all three incoming planes have been validated and attached. A redraw extends the active set's fence. No per-frame glFinish is issued.
3. Three busy sets, an unconfirmed fence, an unsupported source, allocation pressure or a rejected attachment can trigger ordinary upload. Separate ordinary textures preserve the copy path. The renderer retains up to two more decoder frames than the single-set variant. This can increase pressure on the low DMA memory pool. The 20 MiB allocation cap, 24-slot ceiling and 12 MiB free-memory threshold are unchanged. A 720p H.264 frame normally uses 1408/704/704 pitches and 128-byte aligned plane offsets with a guard row on either side. The budget permits up to 13 of these frames. CPU fallback keeps identical strides. Complete allocation failure returns ENOMEM. The test targets a 128 MiB machine.
4. XODK's GPU range ends at physical address 0x03FFAFFF. Raw decoder memory is allocated in that range and the sampled spans are checked before binding. Cache writeback happens once per newly attached picture on the Xbox. WBINVD also evicts unrelated CPU data. This is a presentation experiment and leaves entropy decode, reconstruction and motion compensation on the CPU.
5. Release textures under the GUI context after worker shutdown. One final global fence drains pending GL use records before the borrowed texture objects are deleted. A single two-second wait covers all earlier commands. If that fails, only individually confirmed references can be released. A final destructor check can recover late completions. On persistent timeout up to three allocations and reader references remain quarantined for that instance until process exit. Treat this as a failed run. Do not deploy the experimental build as a dashboard.

The host regression passed 20,000 three-set rotations including unpassed and zero fences, 50,000 threaded AVBuffer handoffs and 1,884,160 geometry combinations. It compiles the real FFmpeg buffer implementation with simulated allocation, alignment and fence behavior. It cannot validate NV2A cache visibility, scanout or real GPU completion.

## Attribution

The MIT binder is adapted from [XODK's back-buffer textures](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/engines/opengl/texture/back_buffer_texture.cpp), its [GPU-use tracking](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/engines/opengl/state/resources.cpp) and Omega's earlier direct-plane prototype. Preserve [XODK's complete notice](LICENSE-XODK.txt). The host test uses the separately supplied [FFmpeg AVBuffer implementation](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavutil/buffer.c), LGPL-2.1-or-later. The application integration and host harness follow Omega's GPL-2.0-or-later terms. Retain the applicable code and notices with any later redistribution.

As of December 31, 2026, [the public GL API](https://github.com/kooscode/xodk/blob/c5199f9ac0d7216e5275cc140d03e657b8495ab5/src/engines/opengl/gl.hpp) could borrow the back buffer. No general pitched L8 plane import appeared in the public issue and PR review through number 18. [Closed PR 11](https://github.com/kooscode/xodk/pull/11) concerned viewport clipping on larger texture destinations. This adapter remains a private experiment.
