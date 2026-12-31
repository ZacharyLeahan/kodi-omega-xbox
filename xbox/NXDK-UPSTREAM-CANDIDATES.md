# NXDK upstream candidates

The comparison build now uses [XboxDev/nxdk `112f0f4a`](https://github.com/XboxDev/nxdk/commit/112f0f4a52076a6db1f8f67c6ca7b118cc9341e9), checked December 30, 2026 after [Omega PR #110](https://github.com/ZacharyLeahan/xbmc-nxdk/pull/110). See [validation](port/tools/nxdk/VALIDATION.md) and the [improvement ledger](port/docs/NXDK-IMPROVEMENT-LEDGER.md).

## December 30, 2026 review

**Four active candidates** remain. Two have open upstream PRs (steady clock and bulk reads). Integer rounding and repeated EOF are local investigations. The broader watchlist also includes the open [AC’97 PR #806](https://github.com/XboxDev/nxdk/pull/806) and [PDCLib memory primitives PR #66](https://github.com/XboxDev/nxdk-pdclib/pull/66), for six distinct items.

### Cross-project evidence at `112f0f4a`

The SDK still pins libc++ at `3111bbf7` and PDCLib at `9d257524`. The steady-clock PR, bulk-read PR, AC’97 PR and memory-primitives PR were all open at this review. The two local PDCLib investigations still need standalone tests. [libc++ pin](https://github.com/XboxDev/nxdk/tree/112f0f4a52076a6db1f8f67c6ca7b118cc9341e9/lib/libcxx) · [PDCLib pin](https://github.com/XboxDev/nxdk/tree/112f0f4a52076a6db1f8f67c6ca7b118cc9341e9/lib/pdclib)

Two additional candidates come from Perfect Dark. **Safe back-buffer acquisition** needs a small program that checks whether the render target can equal the displayed surface and whether rendering makes progress with the merged queue fix. **A numeric title ID option for `cxbe`** would let a build set its save-data identity during conversion. A small packaging test can check both a supplied ID and the existing default. The earlier VBlank queue-retirement fix already shipped in PR #805. [Perfect Dark candidate tracker](https://github.com/ZacharyLeahan/perfect-dark-x-nxdk/blob/port/docs/nxdk-upstream-candidates.md) · [Merged queue fix](https://github.com/XboxDev/nxdk/pull/805) · [Converter options](https://github.com/XboxDev/nxdk/blob/112f0f4a52076a6db1f8f67c6ca7b118cc9341e9/tools/cxbe/Main.cpp)

Scratch Everywhere’s NXDK comparison collected two apples in Appel Level 1 with per-script logging off. Of 726 measured frame intervals, 673 lasted two refreshes, 33 lasted one and 20 lasted three. The XODK build on `9da9255c` held all 720 intervals for two refreshes on the same route. The ports use different frame schedulers and compilers, so this comparison cannot identify an NXDK presentation defect. [NXDK and XODK measurements](https://github.com/ZacharyLeahan/scratcheverywhere-nxdk/blob/192004c6ba43e92b902d814ff98fa2e9a815e4ed/docs/xbox-xodk-performance.md)

### Retired local timestamp patch

Mohamed Rayan Bouchaibi’s [NXDK PR #810](https://github.com/XboxDev/nxdk/pull/810) merged on December 19. It addresses [Nikola Antonić’s request](https://github.com/XboxDev/nxdk/issues/705). Removed both timezone hunks from the runtime overlay. The upstream conversion passed local noon to UTC, a round trip and both null-argument checks in xemu at biases of zero and +300 minutes. The probe does not exercise daylight-saving transitions.

The new compiler wrappers define XBOX. The runtime overlay still needs to enable exceptions. Kodi now links the renamed SDK archives and the standalone video probe uses the relocated kernel library. These are downstream build adaptations.

## In priority order

| Priority | Candidate and status | Proposed fix and next action |
| --- | --- | --- |
| 1 | **Stop the libc++ clock going backward. Submitted, awaiting review.** [NXDK #767](https://github.com/XboxDev/nxdk/issues/767) · [libc++ PR #13](https://github.com/XboxDev/nxdk-libcxx/pull/13) | Backport the [LLVM conversion](https://github.com/llvm/llvm-project/commit/02f1d28ed6b8f33445dae3beed8b6cc8dada4312) that separates whole seconds from fractional ticks before scaling. Respond to review. After merge, track the NXDK submodule update, rerun the standalone test against the new pin, and remove just the clock hunk from [our overlay](port/tools/nxdk/patches/libcxx.patch). |
| 2 | **Preserve pushed-back bytes in bulk reads. Existing PR, ready for independent testing.** [PDCLib PR #64](https://github.com/XboxDev/nxdk-pdclib/pull/64) | Koos’s patch makes `fread` consume bytes supplied by `ungetc` first and reads large requests more efficiently. Run a tiny stock/PR comparison on a retail Xbox: push back a byte different from the original, read a block, and check the returned bytes, element count and file position. The author already tested a debug kit. Report correctness separately from throughput. |
| 3 | **Implement integer rounding in PDCLib. Confirmed stubs, no matching PR identified.** [Six upstream stubs](https://github.com/XboxDev/nxdk-pdclib/blob/9d257524e20e3e1ac90163b37f07702053e36321/platform/xbox/functions/math/lrint.c) · [local implementation](port/xbmc/platform/xbox/FFmpegMath.c) | Implement the six `lrint` and `llrint` variants using x87 conversion with the active rounding mode. First isolate them from FFmpeg. Test positive and negative ties under all four rounding modes, result widths, and invalid-operation behavior at the boundaries. |
| 4 | **Preserve ordinary EOF on repeated reads. Source concern, independent reproduction pending.** [PDCLib read preparation](https://github.com/XboxDev/nxdk-pdclib/blob/9d257524e20e3e1ac90163b37f07702053e36321/functions/_PDCLIB/_PDCLIB_prepread.c) · [fork investigation #1](https://github.com/ZacharyLeahan/nxdk/issues/1) · [related fread work](https://github.com/XboxDev/nxdk-pdclib/pull/64) | The pinned implementation handles an existing EOF flag in the same branch as an invalid read and sets the error flag. Read twice past EOF, inspect `feof` and `ferror`, seek back, and verify the first byte. Compare stock and PR #64 on both small and large reads. If reproduced, separate the ordinary EOF case from the invalid-stream case in each affected path. |

## Feasibility check for a second network interface

The Tailscale hardware run used XODK. Before proposing an NXDK change, build a minimal two-interface lwIP example on stock NXDK. Verify an IPv4 reply exits the intended interface and LAN traffic continues after detach. A reproducible failure or missing public API would justify a specific SDK candidate. [XODK integration notes](XODK-UPSTREAM-CANDIDATES.md#virtual-network-interface-integration)

## Contributions already made

| Date | Contribution and measured result | Follow-up |
| --- | --- | --- |
| 2026-12-07 | Opened [libc++ PR #13](https://github.com/XboxDev/nxdk-libcxx/pull/13) and [reported to #767](https://github.com/XboxDev/nxdk/issues/767#issuecomment-7502280097). On NXDK `848bc0e9` with libc++ `3111bbf7`, the standalone Xbox test recorded 3 backward steps in 1,200 comparisons. The same test with only the conversion changed recorded 0. [Source and both logs](https://raw.githubusercontent.com/ZacharyLeahan/nxdk-libcxx/f9b13c85c2ffe92a1791ff7fd658d3ae5417de83/nxdk-767-test.zip) | Track library merge and SDK adoption separately. |
| 2026-11-24 | Independently tested Koos’s [AC’97 PR #806](https://github.com/XboxDev/nxdk/pull/806), related to [warm-relaunch issue #362](https://github.com/XboxDev/nxdk/issues/362). Stock stalled once in 30 warm launches. Patched completed the first buffer on all 30. Both descriptor lists fit within a page in the stock failure, supporting the codec-reset part of the patch. [Hardware report](https://github.com/XboxDev/nxdk/pull/806#issuecomment-7137358870) | PR open. Retest on request or after a material revision. Once adopted, revisit the [local patch](port/tools/nxdk/patches/ac97-playback.patch). |
| 2026-11-23 | Tested the `memcpy` change from Koos’s [PDCLib PR #66](https://github.com/XboxDev/nxdk-pdclib/pull/66) for [NXDK #780](https://github.com/XboxDev/nxdk/issues/780). In one matched 600-frame Xbox replay, 38.46 → 42.19 game FPS. That result covers the tested workload and the `memcpy` change. [Hardware report](https://github.com/XboxDev/nxdk/issues/780#issuecomment-7116796363) | PR open. Results and audio eligibility criteria are already on the issue. |

## How to revisit the queue

- **First follow-up:** check libc++ PR #13 for review requests or a landing commit. If it lands, verify the NXDK submodule actually contains it before dropping the overlay hunk. For new testing, prioritize the independent EOF probe in [fork issue #1](https://github.com/ZacharyLeahan/nxdk/issues/1). Record host, stock Xbox and patched results for returned bytes, stream flags and position. PR #64 covers related bulk-read behavior and deserves its own pushback test.
- **Keep the owners distinct.** The repeated movie-stop memory issue is tracked in the [XODK queue](XODK-UPSTREAM-CANDIDATES.md). NXDK's PDCLib allocator has a separate routine that walks coalesced reservations. This is source evidence; we have no NXDK hardware reproduction of that defect. [PDCLib allocator](https://github.com/XboxDev/nxdk-pdclib/blob/9d257524e20e3e1ac90163b37f07702053e36321/functions/_dlmalloc/malloc.c)
- **Parked investigations.** The ledger retains the exception/RTTI overlay, SDL shutdown under a missing DMA notification, compressed textures, video mode selection, dynamic loading and large-file offsets. Revisit when a minimal test identifies an owning library and demonstrates a remaining gap on a current pin. The SDL close case and the AC’97 warm-launch case use different triggers. [Improvement ledger](port/docs/NXDK-IMPROVEMENT-LEDGER.md)
- **Handoff after each run.** Record the exact SDK and submodule commits, changed patch, guest or physical console and RAM size, stock/patched result, evidence link, upstream disposition, and the condition for retiring the workaround. Keep downstream adoption open until the relevant Kodi path passes on the new pin.
