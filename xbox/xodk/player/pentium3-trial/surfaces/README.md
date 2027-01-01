# Fenced NV2A video surface experiment

This is an isolated XODK experiment for Omega's planar video renderer. It lets the GPU sample a completed decoder frame directly. FFmpeg still decodes the frame on the CPU. No default build options, SDK files or installed applications are changed by this recipe.

## Reproduce the test

The host regression uses Python 3.10+, GCC and G++ with C++17 and threads, and a configured FFmpeg n9.1 source tree with config.h. It compiles the actual libavutil/buffer.c from that tree. The memory allocator, GPU, video dimension alignment and default decoder callback are simulated. This test does not decode a movie or execute GPU commands.

From the recipe directory in PowerShell, use relative paths to your own inputs. Put your native host compilers on PATH. CC and CXX can select them explicitly.

~~~powershell
$env:FFMPEG_REF = (Resolve-Path ../ffmpeg-n9.1-xodk).Path
python -B build.py host --out ./out
~~~

The tested MinGW-w64 run checked 1,884,160 combinations of width, height and codec, 50,000 handoffs between two threads, cloned buffers, a retained GPU reader, destruction of the bank before the last reader, exhaustion of the contiguous memory budget and simulated allocation failure. It also checks the result of av_buffer_is_writable while another reader owns a reference.

The binder uses the tested XODK v0.1.16-BETA Windows package and a clean [matching source checkout](https://github.com/kooscode/xodk/tree/95f3df3fa0dda94e9c685883062b5909cacb977c), with its [cglm submodule](https://github.com/recp/cglm/tree/144d1e7c29b3b0c6dede7917a0476cc95248559c). Set CGLM_ROOT if that submodule is in a separate checkout. LLVM 21.1.8, including clang++ and llvm-nm, was tested. The script checks source revisions and the SDK library hash because the private C++ layout is version specific.

~~~powershell
$env:XODK_SOURCE = (Resolve-Path ../xodk-source).Path
$env:XODK_SDK = (Resolve-Path ../xodk-package/xodk).Path
$env:LLVM_BIN = (Resolve-Path ../llvm/bin).Path
python -B build.py binder --out ./out
~~~

Prepare two fresh, disposable copies of the same generated Omega source stage. Each must contain xbmc/cores/XboxMP4.cpp, XboxMP4.h and XboxPlanarVideo.h. Each run edits those three files in the named stage. Do not use a source checkout or an existing reference-layout or direct-binding experiment. The patcher checks expected text before writing. To compare with optional instrumentation, insert the same measurement code in both copies first.

~~~powershell
python -B stage.py ../stage-copy --copy-control
python -B stage.py ../stage-direct
$include = (Resolve-Path ./out/surface.cmake).Path
~~~

Add -DCMAKE_PROJECT_INCLUDE="$include" to each disposable XODK CMake configuration. Keep the existing toolchain, flags and decoder objects identical. If another project include injects decoder objects, supply its path with -DOMEGA_SURFACE_BASE and check that it does not add a second binder. Generated surface.cmake adds only bind.o to xbmc. A normal application rebuild from a fresh stage without this project include removes the entire experiment.

The copy control shares the same decoder allocation policy and pitch as the direct build. Its GPU reads an ordinary upload texture, so its previous decoder allocation can become reusable one frame earlier. Compare both with the original renderer and original decoder allocation to separate geometry effects from borrowing.

On the test host, the replay produced 1,241 bytes across the COFF code sections with SHA-256 9b53ca5ca2052d727b1223a75c598bdefad56e973bb59047c85bfb77d7a3b2d6. Debug paths and COFF timestamps can change a complete object hash. Record the final executable hash separately for every measured build.

## Ownership and limits

* Only single-threaded DR1 software H.264 and MPEG-4 Part 2 playback with an unused codec opaque pointer and the default get_buffer2 callback qualify. The visible source is 8-bit planar 4:2:0 up to 1280 by 720. The code accepts aligned coded heights up to 736 before calling avcodec_align_dimensions2. Unsupported layouts stay on the existing FFmpeg allocation path.
* Each plane has a leading and trailing guard row beyond FFmpeg's aligned dimensions. Plane bases are 128-byte aligned. The pitches use XODK's 64-byte linear row alignment and preserve the 2 to 1 luma to chroma stride ratio. A 1280 by 720 H.264 frame aligned to 738 rows has pitches of 1408, 704 and 704 and plane offsets of 1408, 1042688 and 1303936. The bank reserves 1,564,416 bytes before page rounding for this layout.
* The GPU can address only the low range through 0x03FFAFFF in this SDK, even on a 128 MiB console. The bank allocates cached, physically contiguous pages with a 20 MiB cap, at most 24 allocations and a 12 MiB free-memory threshold. At most 13 of the above 720p frames fit. Ordinary aligned CPU buffers keep identical pitches under pressure. A CPU allocation failure still propagates ENOMEM.
* The bank uses atomic references and an AVBuffer finalizer. FFmpeg's own pool mutex can be a no-op in a thread-disabled build. Each GPU reader holds a real AVBufferRef, so FFmpeg sees another reader and the decoder cannot reclaim the slot. Every new direct draw and every redraw gets an XODK completion fence. An unpassed previous fence causes a copy fallback without waiting in the direct submission path.
* The adapter validates all three textures, spans and physical addresses before changing any borrowed storage. CPU writes are flushed once before exposing a new cached frame. The privileged WBINVD operation is Xbox-only and evicts unrelated CPU cache lines. A store fence alone does not write back dirty cache lines. Borrowed and ordinary textures are separate, and the adapter does not alter the GL unpack settings or switch render targets.
* The GUI thread must still release textures with the correct GL context active after worker shutdown. Fencing before deletion drains XODK's pending-use list. If the last fence cannot be confirmed after two seconds and a final teardown check, the experiment intentionally retains one allocation and AVBufferRef for that failed playback instance until process exit. This protects DMA ownership. It is a stop condition for the test.
* An already instrumented film stage receives direct, copied, busy and slots fields. These count successful player submissions, fallback conditions and allocations. They cannot prove scanout. On a plain stage the recipe omits the measurement counters. Verify physical output, unique frames, color, seeking, pausing, stopping, repeated opens, memory recovery and a long high-motion run before considering wider use. Compare the same encoded frames and audio with a regular kernel and no continuous polling.

## Upstream status and credit

[The XODK OpenGL API](https://github.com/kooscode/xodk/blob/c5199f9ac0d7216e5275cc140d03e657b8495ab5/src/engines/opengl/gl.hpp) exposes UseBackBufferAsTexture for the window. The public GPU API has texture-offset commands, fences and state invalidation. A raw GPU renderer would have to implement the complete draw and manage state transitions. The GL adapter here accesses private texture objects. It must remain an opt-in test until a supported interface or an independently validated renderer replaces it.

The December 31, 2026 review of [XODK issues and pull requests](https://github.com/kooscode/xodk/issues?q=is%3Aissue+OR+is%3Apr) through number 18 found no pending import API for caller-owned linear L8 planes. [Closed PR 11](https://github.com/kooscode/xodk/pull/11) covers viewport clipping on a texture destination. [GL draw optimizations](https://github.com/kooscode/xodk/commit/6c87787372bc) and [GPU-wait profiling](https://github.com/kooscode/xodk/commit/bfc49def5553) merit separate tests on a matching newer SDK.

The MIT adapter derives from the XODK contributors' [back-buffer texture implementation](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/engines/opengl/texture/back_buffer_texture.cpp), [GPU-use tracking](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/engines/opengl/state/resources.cpp) and Omega's earlier direct-plane experiment. Preserve [the XODK notice](LICENSE-XODK.txt). The stage and test use Omega's GPL-2.0-or-later terms. The host check builds [FFmpeg's AVBuffer implementation](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavutil/buffer.c) under its existing LGPL-2.1-or-later notice, with the source supplied separately. Keep the upstream licensing and source obligations for any binaries distributed. The test outputs are private build artifacts.

## Same SDK, ordinary texture ownership with streaming stores

With the same SDK and source variables as the binder, use a separate output directory and run
`python -B build.py upload --out ./upload-out`. Include the generated upload.cmake in place of surface.cmake.
This selects one replacement XODK translation unit at link time. Skip stage.py for this test.
The helper calls the standard texture code for anything outside its narrow alignment and pitch requirements.
Run `g++ -O2 -std=c++17 memtest.cpp -o memtest.exe` and `./memtest.exe` on x86-64 to check the original SSE1 loop and guards.
Host tests cannot measure write combining on Xbox. The local recipe generates a modified copy of XODK's MIT-licensed images.cpp.
Keep the XODK notice and the GPL notice on the added code. No SDK checkout changes are required.
