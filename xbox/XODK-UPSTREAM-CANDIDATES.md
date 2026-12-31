# XODK upstream candidates

After [Omega #110](https://github.com/ZacharyLeahan/xbmc-nxdk/pull/110), the Windows build moved to [XODK v0.1.16-BETA](https://github.com/kooscode/xodk/releases/tag/v0.1.16-BETA) (`95f3df3f`), the latest published beta checked December 30, 2026. [SDK pins](https://github.com/ZacharyLeahan/xbmc-nxdk#xbox-sdk-revisions)

The stock SDK now includes the [audio lead adjustment](https://github.com/kooscode/xodk/commit/f606a1e7a). We removed the local patch and the script that modified the SDK archive. The new build reused FFmpeg and SSH libraries and passed kernel import checks. The SDK doctor found LLVM 21, LLD, Python and GDB. It did not detect our custom xemu install or a network console. Earlier physical audio measurements have yet to be repeated on this SDK.

In 128 MiB xemu with 19 synthetic game entries, XBE `165fcff2ff3a6ee6b8a3a3bcfbdf284dca7a720560cdf4e0812247223e9663c3` exercised all six Play collections and MCP. Six games matched Couch, five also matched Insignia and four had live activity at the time of the query. After the NXDK build fixes, XODK XBE `28336ee5a3fdd693f2c458838be2ac80a80aebd466b72be5726176e990e295c3` passed the five local queries and combined filter. Live activity was unavailable on two boots of the final XBE.

A clean v0.1.14 application build linked the stock SDK runtime, passed the kernel-import check and produced an XBE. In 128 MiB xemu the new executable initialized Estuary Home and served FTP. This build reused the existing FFmpeg and SSH archives. On December 14–15, the add-on test builds on this revision played [live radio with HDMI audio](ADDON-PARITY.md#physical-radio-and-resource-checks) and [a local Jellyfin fixture](ADDON-PARITY.md#jellyfin-and-subtitle-hardware-regressions) on a physical 128 MiB Xbox. The two remote services reported ready locally. End-to-end remote routing still needs separate verification.

On December 20 a v0.1.15-BETA build made on Windows ran on a physical 128 MiB Xbox under OXOS v0.6.11-BETA, started as an XBE. Menus, the Games wall, an AVI movie, music with a visualizer, a screensaver and FTP worked. It reused the FFmpeg and SSH archives. Two Windows tool problems need a minimal report before filing upstream: `xodk profile` and `xodk doctor` look for `clang` without `.exe` under `XODK_LLVM`, and `xodk discover` found no console on a PC with several network adapters. Passing the console's address works.

Some xemu boots failed to initialize randomness for HTTPS. Subsequent boots with the same binary succeeded. Keep certificate checks enabled. Reproduce with a minimal application and compare physical cold starts before classifying this as another SDK candidate. [Build evidence](ADDON-PARITY.md#builds-and-regression-results)

## Count on December 30, 2026

**3 active Kodi-tracked SDK candidates** remain. All three are integration proposals with downstream examples or hardware evidence. The memory-release correction shipped in v0.1.14, and the released 128 MiB packaging option passed the physical Xbox check. The separate memory-unit PR closed without merging. The external-source rebuild issue also closed. [XODK PR #9](https://github.com/kooscode/xodk/pull/9) · [XODK issue #10](https://github.com/kooscode/xodk/issues/10)

### Scratch Everywhere check against upstream `dev-main`

Scratch Everywhere builds its Xbox release from `9da9255c`, 15 commits past the `v0.1.16-BETA` tag used by Kodi. The Mac build used that checkout for the headers, target libraries and native packaging tools. In xemu, Appel Level 1 collected two apples and presented all 720 measured frames exactly two refreshes apart (30.00 FPS over 24 seconds), matching the earlier v0.1.15 run. The build supplies a second CMake consumer for proposal 1. Kodi’s hardware probe remains the evidence for using an extracted release. [Scratch Everywhere build](https://github.com/ZacharyLeahan/scratcheverywhere-nxdk/commit/192004c6ba43e92b902d814ff98fa2e9a815e4ed) · [SDK comparison](https://github.com/kooscode/xodk/compare/v0.1.16-BETA...9da9255cbc6b0e5f0b6df9e9815acdffac61d954)

**One additional Scratch Everywhere proposal — change the timeout on an open TLS connection.** The public SDK accepts a timeout when opening a connection. Scratch Everywhere’s native XODK networking backend carries a small patch to change that timeout before later reads and writes. The Appel build used the mbedTLS backend. Before proposing the API, use the native backend to test a short read timeout followed by a successful read on the same connection, and check write timeouts separately. [Public API](https://github.com/kooscode/xodk/blob/9da9255cbc6b0e5f0b6df9e9815acdffac61d954/src/network/tls/tls.hpp) · [Consumer calls](https://github.com/ZacharyLeahan/scratcheverywhere-nxdk/blob/192004c6ba43e92b902d814ff98fa2e9a815e4ed/source/net/tls/xbox/tls.cpp) · [Downstream patch](https://github.com/ZacharyLeahan/scratcheverywhere-nxdk/blob/192004c6ba43e92b902d814ff98fa2e9a815e4ed/cmake/patches/xbox-tls-timeout.patch)

## Active proposals

| Priority | Candidate and status | Proposed change and evidence needed |
| --- | --- | --- |
| 1 | **CMake with the public SDK works for a minimal C++ title.** [Tested toolchain](xodk/tests/ram/release-toolchain.cmake) | The v0.1.13 compiler and linker wrappers built the RAM probe without an XODK source checkout. It booted on the upgraded Xbox. A small example and reusable packaging step are candidates for upstream discussion. [Build inputs and hardware result](tools/xodk-hardware/RESULTS.md#cmake-with-an-extracted-release) |
| 2 | **Caller-supplied MPEG input verified.** Kodi accepts a seekable reader and handles short reads across packet boundaries. [Fork demuxer](port/lib/xodk-video/media/video/program_stream.cpp) | On the same fixture, the fork matched upstream v0.1.13 on audio and video bytes, picture timestamps, seeks and EOF. A physical Xbox played and sought through both disk and HTTP copies. Propose the reader contract and fragmented-read regression upstream. [Hardware results](tools/xodk-hardware/RESULTS.md#mpeg-program-stream-input) |
| 3 | **Public virtual network interface lifecycle.** | Expose attach, input, output and detach through the public SDK. See the physical Ethernet probe below. |

At `9da9255c`, video still opens a filesystem path. A caller-supplied reader would let disk, HTTP and memory inputs share the decoder. For networking, XODK already implements a carried interface internally. Proposal 3 is to expose a supported lifecycle in the packaged SDK and rerun the existing Ethernet probe using only public headers. [Video API](https://github.com/kooscode/xodk/blob/9da9255cbc6b0e5f0b6df9e9815acdffac61d954/src/media/video/video.hpp) · [Internal interface](https://github.com/kooscode/xodk/blob/9da9255cbc6b0e5f0b6df9e9815acdffac61d954/src/network/stack_thread.h) · [Packaged network headers](https://github.com/kooscode/xodk/blob/9da9255cbc6b0e5f0b6df9e9815acdffac61d954/src/network/network.mk)

## Virtual network interface integration

Kodi's WireGuard interface uses lwIP source headers. On physical Ethernet, a standalone v0.1.11 title added a virtual interface, received and answered an echo, removed the interface and continued serving LAN requests. The v0.1.13 release omits the lwIP interface header, and its public networking API has no equivalent lifecycle operations. A public interface for attach, input, output and detach remains an upstream candidate. [Probe and hardware results](tools/xodk-hardware/RESULTS.md#virtual-interface-and-ethernet) · [Chorus2 over Tailscale](OMEGA-PARITY.md#chorus2-over-tailscale)

## 1. Fix incomplete memory release across kernel reservations

**Earlier stock releases failed on a physical 128 MiB Xbox and in xemu. The Kodi workaround passed on both.** This belongs to XODK's C runtime. Its heap can combine adjacent mappings. The old `munmap` tries to release the reservation at the starting address and can report success without accounting for the requested length. This can leave another reservation allocated or release too much on a partial request. NXDK's PDCLib allocator has a separate release implementation. [XODK runtime at v0.1.13](https://github.com/kooscode/xodk/blob/v0.1.13/src/runtime/c/memory_mapping.cpp) · [Kodi fix and parity results](https://github.com/ZacharyLeahan/xbmc-nxdk/pull/23)

| Evidence | Result |
| --- | --- |
| Standalone XBE on XODK v0.1.11 in xemu | Stock failed the combined adjacent/partial-range test. The port fix passed. The probe checks page states with `VirtualQuery`, including a committed suffix outside the requested range. |
| Paired Kodi runs in xemu | After 30 movie stops, free RAM changed from 77,776 to 62,672 KiB with the original runtime and from 77,968 to 79,536 KiB with the fix. These figures measure the application workload. |
| Physical Xbox, v0.1.11 | Both range checks failed on stock and passed with the override. Both 30-stop playback runs ended with 71,752 KiB free. [Hardware measurements](tools/xodk-hardware/RESULTS.md) |
| Physical Xbox, v0.1.13 | This release also failed both range checks on stock and passed both with the override. Its runtime source matches v0.1.11. No matching issue or PR surfaced on 2026-12-10. [Page states](tools/xodk-hardware/mapping-checks.csv) |
| 64 MiB xemu, stock v0.1.14, December 13 | Kodi’s standalone probe passed both cases without the override. Both calls returned zero, partial pages were reserved, the untouched suffix remained committed and the fully covered first reservation was free. |

**Shipped in v0.1.14.** ChrisGPlugs contributed the upstream fix and a three-case regression. The upstream report records 1/3 passing before the fix and 3/3 afterward in xemu and on a 64 MiB Xbox. Kodi’s measurements above used earlier SDK releases. The source hash gate bypasses Kodi’s override on v0.1.14. Repeat the matched movie-stop workload on physical hardware before closing downstream adoption. [Merged XODK PR #8](https://github.com/kooscode/xodk/pull/8) · [Release notes](https://github.com/kooscode/xodk/releases/tag/v0.1.14) · [Kodi probe](xodk/check-memory-mapping.cpp)

## Contribution and release history

| Date or release | What happened | Relevance on a future upgrade |
| --- | --- | --- |
| 2026-12-03 | Our [PR #1](https://github.com/kooscode/xodk/pull/1) merged. It ships picolibc’s x86 floating-point environment header so callers see the rounding modes and environment type used by the runtime. The published regression evidence covered xemu. | Reuse the PR’s rounding-mode test when checking packaged headers. |
| v0.1.8 | Upstream fixed disc-file discovery and handling of filenames containing a colon. [Issue #2](https://github.com/kooscode/xodk/issues/2) | Check old packaging workarounds against the released disc-file rule. |
| Verified on hardware | **128 MiB packaging verified on hardware.** Upstream Make and Kodi’s CMake packaging can both use XODK’s released CXBE option. | Both enabled probes had 127 MiB available at startup. The default-limit control had 63 MiB available on the same console. Kodi now passes `-LIMIT64MB:no` at packaging time. [XODK #3](https://github.com/kooscode/xodk/issues/3) · [Measurements and reproduction](tools/xodk-hardware/RESULTS.md) · [Packaging](xodk/application/build.sh) |
| v0.1.10 | Upstream added the 128 MiB title option and clarified resize failure reporting. With the GPU running, the documented resize sequence destroys the renderer, resizes, then recreates it. [Memory issue #3](https://github.com/kooscode/xodk/issues/3) · [Resize issue #4](https://github.com/kooscode/xodk/issues/4) | Verify the XBE flag and renderer lifecycle separately. |
| v0.1.11 | Upstream fixed drawing outside the viewport. [Viewport issue #5](https://github.com/kooscode/xodk/issues/5) | Use a clipped test scene if a similar symptom recurs. |
| v0.1.12 | Upstream added drawing video into a caller-owned texture, sound and clock access during frame-by-frame decode, and a triple-buffer presentation fix. [Release](https://github.com/kooscode/xodk/releases/tag/v0.1.12) | Test these APIs on the same clip and display mode before proposing more video integration work. |
| v0.1.13 | Upstream ships compressed DDS uploads, per-pass GPU timing, additional APU controls and a virtual controller. [Release](https://github.com/kooscode/xodk/releases/tag/v0.1.13) | Try the shipped APIs on a matching build before proposing equivalents. Kodi cover preloading and HTTP movie transport remain application work. |

When a candidate moves, append the date, upstream issue or PR, SDK revision tested, and observed result. Record upstream release and downstream adoption separately so a shipped fix stays visible until the local workaround can be removed.
