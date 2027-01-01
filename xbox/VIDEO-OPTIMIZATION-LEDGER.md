# Modern Codecs on Legacy Silicon — Breaking the 733 MHz Barrier

[Clean Release decision](PLAYBACK-RELEASE.md) · [Earlier engineering report](PLAYBACK-MORNING.md)

The clock stays at **733 MHz**. The physical Xbox has **128 MiB** of unified memory, a P6-derived CPU with 128 KiB L2, MMX extensions and SSE1, and an NV2A. The goal is to give every source picture a real scanout deadline while the audio device keeps receiving samples. The biggest gain on our first complete 720p30 movie came from finding time the CPU was **idle**.

Use the [journal](PLAYBACK-JOURNAL.md) for chronology, [ceiling report](VIDEO-CEILING.md) for playback limits and [encoding guide](BLURAY-ENCODING.md) for library preparation. [Issue 116](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/116) describes this ledger. [Issue 114](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/114) proposes stricter acceptance criteria than the [first movie trial](xodk/tests/playback/movies/criteria.md).

The [720p24 H.264 research plan](H264-720P-RESEARCH.md) tracks phase 4 hypotheses and the evidence required to adopt or reject them after Redux and the Playback Atlas.

## Decisions by technique

| Change | Finding | Decision |
| --- | --- | --- |
| [HTTP reader and shutdown](#shutdown-and-ownership) | Constructor and destructor disagreed on the reader layout | Reject mismatched packages, including the old freeze builds |
| [Pentium III prediction](#pentium-iii-prediction) | Direct MMX interpolation helped. A larger cache of completed predictions had negligible reuse | Keep exact baseline paths, isolate the restored dispatch |
| [Reference storage](#reference-traffic) | Pitch changed the sign of the copy result | Measure at production pitch. Test early hints independently |
| [Direct display](#surface-ownership) | First-600 median draw cost fell 6.02 to 0.32 ms | Use a fenced fallback-capable experiment |
| [Disk and network](#source-delivery) | Long idle stalls followed oversized refills | Bound custom AVIO, overlap aligned local reads |
| [Part 2 residuals and motion](#part-2-decode) | A short table beat larger and hand-written alternatives in cost vs complexity | Candidate with ordinary parser fallback |
| [Cadence and sound](#cadence-and-sound) | Throughput alone left poor visible cadence | Schedule against absolute refresh numbers |
| [Profiling and memory](#measurement-cost) | Diagnostic overhead is large at this margin | Separate OXOS attribution from regular-kernel trials |

## Performance timeline

Each row has its own control. Rows overlap and their gains cannot be added. Unless labelled otherwise these are physical 128 MiB Xbox tests with XODK 0.1.16-BETA, 1280×720 display near 60 Hz, regular kernel, profiler off. Older YouTube trials count handoffs or matched HDMI content as specified. Later movie trials count source timestamps actually latched by the display controller. Fast relaxes H.264 loop filtering. No Adaptive or non-reference discard result counts as full speed.

| Workload and measurement | Within-workload comparison | Journal and evidence |
| --- | --- | --- |
| 854×480p25 native YouTube, Fast, **OXOS** | 19.18 → 24.73 → 24.81 fps | 02, [MMX runs](tools/youtube-480p-mmx.csv) |
| 720p24 MPEG-2, 20 s, combined player changes | 425 → 480 of 480, CPU 96.88 → 91.48%, minimum RAM 48.54 → 43.70 MiB | 05, [trial table](xodk/tests/playback/benchmarks.csv) |
| 720p25 native YouTube Fast, opening 600 | 22.13 → 24.99 fps, longer candidate averaged 23.73 | 09, [display study](xodk/tests/playback/p3/README.md) |
| 720p25 H.264, identical compressed packet replay, decoder only | 42.055 → 42.048 s with signed intermediate reuse | 13, [longer replay](xodk/tests/playback/p3/assembly/README.md#longer-decoder-replay) |
| 720p30 Big Buck Bunny Q3, Part 2 + stereo AAC, local [586,605) s | 27.824 → 29.105 → 29.507 → 29.974 → 30.000 fps, 570 pictures | 19–23, [I/O](xodk/tests/playback/readahead/io-hot.csv), [VLC](xodk/tests/playback/vlc/vlc-peak.csv), [motion](xodk/tests/playback/motion/README.md), [pacing](xodk/tests/playback/pacing/README.md) |
| Same movie, full local player, 19,037 source pictures | 659.918 → 634.568 s. Both showed every picture. Holds ≥100 ms fell 68 → 0 | 19 and full-film series below. Combined player comparison |
| Clean Q3 local full movie and measured repeat | 19,037 of 19,037 labels in each capture. All 19,035 measured interior holds match the camera | 62–63, [independent HDMI](xodk/tests/playback/release/ordinary.md), 79598d07ce and 90fd43fbee |
| Same Q3 LAN window, stock control and combined candidate at 17 slots | 25.440 to 26.465 fps. Both fail | 68–73, [transfer and decoder](xodk/tests/playback/lan/combined/README.md), 424ae17a6e |
| Same Q3 LAN window, runtime costs | 25.440 regular to 24.902 OXOS to 23.692 with short capture | 69, [kernel bracket](xodk/tests/playback/lan/profile/README.md), d967dad8e1 |
| Direct 720p24 H.264 High chart with sound, disk and LAN | 21.930 and 21.776 fps. Both finished late with all 1,440 pictures | 71, [matched routes](xodk/tests/playback/charts/README.md), ac7df8e918 |
| 600 Q3 opening pictures, reader retirement, disk | 992.722 to 594.436 ms total draw time | 72, [fenced retirement](xodk/tests/playback/lease/physical.md), 568601ded1 |
| Entire original 720p30 Q5 Bunny file over HTTP | Control lost 64 ms of mixer audio. Combined lost none, all 19,036 holds exactly two refreshes | 76, [full measured replay](xodk/tests/playback/lan/combined/full/README.md), 474aa50f10 |
| Clean main and integrated Release, Q5 wired HTTP | 391 → 0 missing labels, 67 → 0 holds ≥100 ms, 0.957499× → 1.000004× | 82–83, [full HDMI](xodk/tests/playback/integration/results/README.md), 80eb7daad4 |
| Host fault injection with no advancing renderer | Five simulated cases stuck at 60 s → all terminate after 4 s of due blockage. A slow renderer finishes. | 84, [worker harness](xodk/tests/playback/integration/test_handoff.py), 62bde560af |
| Clean HD XBE `34925daf` after the watchdog, Q5 HTTP and Q3 local | Both 19,037 / 19,037. No deep-mute hits. Disk seek latency above 1 s in 3 of 4. | 87, 89, [complete captures](xodk/tests/playback/integration/results/README.md), 1426789eaf and d902e04448 |
| Same candidate, Sintel Q4 and Tears Q3 HTTP | 15,482 and 12,590 identifiable holds. No incorrect length or linked phase. | 88, [limits of scoring](xodk/tests/playback/integration/films/README.md), dbe93b0be3 |
| Same candidate, 720p24 codec controls on disk and HTTP | AVC Baseline passed 20 s. AVC High 21.90 and 21.54 fps. MPEG-2 cadence below 95%. | 90, [codec charts](xodk/tests/playback/integration/results/charts.csv), 66c9641686 |

## Shutdown and ownership

**Integrated Release follow-up.** Preserve the HTTP pointer and socket offsets in every translation unit, even if the reader is disabled. Verify the constructor, allocation and destructor in the actual PE and compare the final XBE code. Only the earlier main baseline lacks the pointer. The integration additionally watches for a renderer that has stopped consuming pictures while the worker still holds frames. This is a separate failure mode. Earlier logic considered the final handoff only after the worker queue emptied, which a blocked display could prevent. [Journal entry 84](PLAYBACK-JOURNAL.md) explains the deterministic host fault test.

A destructor that touches a worker which was never allocated can invalidate every performance result. In all three images associated with the freezes, a stale inline factory allocated **96** bytes while its upgraded HTTP consumer required **104**. Offset four held an invalid worker value. A bookmark lookup can open and close an HTTP reader even on a failed probe. The [linked-image check](xodk/tests/playback/lifecycle/HTTP-ABI.md) in `bc1eacb183` also rejects symbols that belong to another XBE. Always rebuild all header consumers together.

Reproduce with the [lifecycle harness](xodk/tests/playback/lifecycle/README.md) from `175cad735a`. The coherent build completed ten physical tests, including seek, Stop, end of stream, stream destruction and repeated launches. Close took 37–156 ms including synchronous diagnostic writes. The 128 MiB xemu pass covered seven local opens. Keep the broken builds quarantined. No CPU trace survived the old hang, so this is the strongest explanation, not proven historical causation. A separate [mutex interleaving](xodk/tests/playback/mutex/README.md) (`de277279f3`) is reproducible on the host. No evidence ties it to the freezes.

## Pentium III prediction

The first 4,441 samples put 32% of self time in luma filters and 9.8% in chroma. `5e0d0b9a50` uses MMX explicitly to keep the compiler from requiring SSE2 and retains a sliding chroma row. The [scalar oracle](xodk/player/test-h264-mmx.c) checked 12,369,920 pixels. Verify the [branch-default patch list](xodk/player/build-ffmpeg.sh) before adding any optional dispatch. The 480p25 Fast regular-kernel run reached 1,615 pictures in 64.670 s with one late picture. Normal reached 23.35 fps and starved 220 times.

`7f84013d27` adds the [optional n4.4 kernels](xodk/player/pentium3-trial/README.md) around the modern parser. See Michael Niedermayer, Loren Merritt and Daniel Kang's [MMXEXT interpolation](https://github.com/FFmpeg/FFmpeg/blob/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1/libavcodec/x86/h264_qpel_8bit.asm) and the [2022 removal](https://github.com/FFmpeg/FFmpeg/commit/4011a76494a5ff6844312813bc753aae8e54c2f0). Retain the per-file FFmpeg LGPL and x264 ISC notices. Test all active put and average phases, input guards, negative strides, rounding including saturation, and x87 after MMX. Do not remove EMMS across an unknown call boundary.

`b92f1cdd33` reuses unrounded horizontal taps **within** one prediction. Both [strip kernels](xodk/tests/playback/p3/assembly/source/strip.md) passed 204,800 checks each. A hot 16-wide phase-6 put went from 3,112 to 1,801 cycles. Dispersed inputs took 4,839 and 4,799. On longer real packets the 25 fps result was effectively even. At 24 fps it went from 45.075 to 44.565 s, still only 18.11 fps for the worst hundred. Retain as an experiment. The [archive replay](xodk/tests/playback/p3/assembly/verify_archive.py) from `1cdf709795` needs no recordings. Packet sizes and timestamps are weaker than compressed payload digests.

## Reference traffic

`8eb5a6bd63` compared a single SSE1 copy of three planes and literal prefetch offsets. A 1,344-byte pitch gave +1.53% and +1.67% for the copy. The [actual 1,408 pitch](xodk/tests/playback/p3/assembly/README.md#same-pitch-confirmation-on-the-xbox) gave −1.23% and −2.16%. Matching 115 pictures per stream over nine modes establishes short-prefix agreement. Whole-prediction lookup hit only twice in 208,429 requests in one confirmation. Avoid both changes. Check the generated i686 instructions, stack frame and actual pitch on each build.

**Historical control.** Han Chen's [2003 thesis, chapter 3](https://www.cs.princeton.edu/techreports/2003/675.pdf#page=54), tables 3.1 and 3.4–3.7, gives the following sequence for **one MPEG-2 stream**. See also Han Chen, Kai Li and Bin Wei, [ICME 2002](https://doi.org/10.1109/ICME.2002.1035779) and [2005 journal abstract](https://d3ccyth396mz21.cloudfront.net/publications/memory-performance-optimizations-for-real-time-software-hdtv-decoding). The staged numbers below come from the thesis.

| Version | Change | fps | Motion compensation ms | Display ms |
| --- | --- | ---: | ---: | ---: |
| V0 | MSSG baseline | 14.06 | — | — |
| V1 | MMX and SSE | 32.02 | 9,045 | 8,716 |
| V2 | 8×8 block storage | 35.13 | 6,984 | 8,336 |
| V3 | Early explicit prefetch | 39.96 | 3,922 | 8,350 |
| V4 | Interleaved output | 62.09 | 4,216 | 882 |

These times cover all 772 fish pictures (27 I, 240 P, 505 B) at 1280×720. Hardware was a 933 MHz Pentium III, PC133 SDRAM (256 MB), GeForce256 AGP 4X with a YUYV DirectDraw overlay and hardware colour conversion. Windows 2000 Pro SP1, DirectX 7 and Visual C++ 6 SP5 Release favoured speed. The second 720p sequence reached 67.57 fps. These are historical decoder/display results, with no Xbox audio guarantee.

The actual idea in figure 3.7 is to derive reference addresses **after the motion vectors**, then overlap hints with block residual decoding. Adjusting distance immediately before motion compensation does not test this. Each 8×8 byte tile packs even rows followed by odd rows into two 32-byte lines. An arbitrary reference can straddle four tiles, and H.264 six-tap filtering reaches further still. On Xbox a duplicate padded 1,408-pitch YUV420 720p frame costs at least 1,520,640 bytes without guard rows. For each 25 fps reference rewritten in full that also adds about 76 MB/s of read plus write traffic. Measure edge fallback, hint duplication and construction cost before considering a second layout. Never prefetch outside validated references.

## Surface ownership

`07970c2144` implements [three separately retired texture sets](xodk/player/pentium3-trial/ring/README.md). Cached contiguous Y/U/V storage can serve both prediction and sampling. The CPU completes reconstruction, the GPU samples the planes, and the fence protects the last texture reference until the GPU retires it. Allocation or layout failures require the copy path. Keep the XODK MIT notice. The [profile](xodk/tests/playback/p3/README.md) shows about 94.7% less median draw time. This does not make NV2A an H.264 decoder.

Chen's final gain hid AGP writes under macroblock work. The remaining 0.32 ms median in Omega leaves less than 1% of a 40 ms budget even if eliminated completely. Do not add the historical speedup to the measured direct-surface gain. The earlier [NV2A trials](tools/youtube-nv2a-hardware.csv) in `000fba6472` illustrate the cost of moving prediction without removing reference dependencies. MPEG-2 differs. In `fc9730d9ba` the row provider writes to one of five slots, tracks B-frame reorder and drain, and falls back to four with copies if necessary.

## Source delivery

**MP4.** All 63 long idle holds matched 9,436,762-byte indexed AVIO refills within four frames. Five other long holds remained. Follow [FFmpeg's index buffering change](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2015-July/091622.html) and the [interleaving discussion](https://ffmpeg.org/pipermail/ffmpeg-devel/2023-March/307919.html). `17e0eda257` limits growth on custom input, preserves [all packets on nine films and nine seek replays](xodk/tests/playback/avio/README.md) and overlaps local reads with a generation-checked [4 MiB producer](xodk/tests/playback/readahead/README.md). The simpler synchronous 64 KiB cap alone cut worst reads 615 → 21 ms local and 1,043 → 30 ms LAN. Recheck the seek race with the host cursor test before timing.

**YouTube.** `e5205c2629` serializes transfers between separate audio and video queues. Under load, [receive exhaustion](tools/youtube-network-hardware.csv) went from 178 at 64 buffers to 36 at 128. Serialized 192 KiB transfers with short-lived high priority workers reached zero at 64 with eight buffers left. See the [isolated control](xodk/tests/network/README.md). Local disk, HTTP movies and two-track native YouTube have different bottlenecks. Keep SDK attribution separate.

## Part 2 decode

OXOS attributed 26.5% of hot self samples to `mpeg4_decode_block`. `9e207dcb41` uses a [10-bit signed lookup](xodk/tests/playback/vlc/README.md) with parser fallback. Large and assembly alternatives reached 28.617, 28.859 or 29.155 fps versus 29.105 for short C. The 128 KiB table has a smaller active subset for fixed quantizers. Each i686 reader variant passed 2,621,440 test cases. `504338a51b` checked all 173,895 visible host decodes across nine films using the same reference transform. This is independent of H.264 CABAC and CAVLC.

`b724f682c4` combines [full-width SSE1 copies and paired MMX prediction](xodk/tests/playback/motion/README.md) with aligned storage and read offsets. Reject the initial 96-byte spilling frame. The alternating-register version passed 645,120 FFmpeg pixels, 2,820,096 scalar cases and every unsigned byte pair. Test the window in the timeline and the entire movie. At 99% peak CPU, the last milliseconds matter.

## Cadence and sound

`9dd70f6639` targets [absolute display slots](xodk/tests/playback/pacing/README.md) from the playback epoch. Prepare early, release the picture lock, then yield until the edge preceding scanout. Correct sustained clock disagreement, rebase after a seek and preserve late pictures. Lower decoder priority for HD movies separately from native YouTube. The 1,697-picture local tail went from 654 to **1,696 of 1,696** ideal holds. The same Q3 stress over LAN remained suspect. Do not certify a network path from the local result.

`050dfe3585` pairs [PCRTC receipts](xodk/tests/playback/meter/README.md) with independent audio probes. All 599 intervals of a numbered 600-picture control agreed with Cam Link. A short mixer fill can insert silence before the APU reports any underrun. [Grade full runs](xodk/tests/playback/movies/grade.py) (`f4d010644c`), retain raw traces privately, and preserve audio packet timing separately from source correlation. A device queue estimate and recorded HDMI offset are different measurements.

## Measurement cost

The [same Q3 hot interval](xodk/tests/playback/readahead/README.md#profiler-cost-and-interpretation) ran at 27.824 regular, 26.021 OXOS idle recorder and 24.282 fps with sampling. The 500 Hz, 6,011-sample trace guides investigation. It cannot qualify a release. Use the [isolated Release recipe](xodk/tests/playback/release/README.md) (`8b00756a40`), match symbols and XBE, then compare ordinary with measured on the regular kernel. The prototype observer added 1,360 KiB of preloaded memory. This does not establish its CPU cost.

The [64 MiB guest trials](xodk/tests/playback/limited/README.md) in `3b3fafdfef` isolate allocation failures from Xbox performance. [XODK candidates](XODK-UPSTREAM-CANDIDATES.md) cover the mutex race and [364 avoidable preload pages](xodk/tests/playback/limited/SDK.md). Both need broader validation. No NXDK defect follows from these XODK results.



## Full-film series

[First matched pair](xodk/tests/playback/movies/README.md), journal 28. XBE `f9ca3be1` produced every source timestamp on disk and LAN. On local Q3 the CPU averaged 72.96%, first picture was estimated at 677 ms and minimum free memory was 24.23 MiB. LAN needed 77.15% average CPU but ran out of time in dense sections. APU underflow count stayed zero on both. The mixer's 352,256 missing LAN sample frames still disqualify that path. [Reconstruct the intervals independently](xodk/tests/playback/movies/audit.py).

## Sparse inverse transform

**Rejected for now, journal 29.** The [six MMX alternatives](xodk/tests/playback/idct/README.md) revisit Michael Niedermayer's transform, later converted to x264asm by James Darnley. In the Q3 OXOS trace, add represented 735 of 6,011 samples and put 89. A DC-only put shortcut targets the smaller share. Even transferring its first 1.144× isolated gain perfectly would save about 0.19% of sampled CPU time. Across two independent host runs, no candidate won consistently in both films. The i686 comparisons checked the linked unmodified Xbox object against assembly on guarded rows, actual dequantized samples, signed rounding and x87 state. Keep the original. This is a host rejection, with no new console timing claim.

## What the linked decoder actually selects

See the [369-entry dispatch inventory](xodk/tests/playback/dispatch/README.md), journal 31. This is an audit of linked code. The table initializers ran under a Pentium III CPU model against the matched XBE sections. They picked the same named callbacks on the observed and clean builds. Independent hardware traces cover 539,493 eligible fractional requests. Host wrappers counted selected paths on 11,656 pictures. The older OXOS captures sampled 12,899 packet-worker PCs. None of these denominators can replace another. Blank call fields are unknown.

* **Already present.** The FFmpeg [2010 metadata change](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2010-February/028262.html) by Michael Niedermayer removed a mapping and a separate stride in H.264 prediction. The residual b8_stride in n9.1 error resilience is a different use. Jason Garrett-Glaser's [DC occupancy tracking](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2011-January/034766.html) survives in [CABAC](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_cabac.c), [CAVLC](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_cavlc.c) and the [reconstruction checks](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mb.c). The [generic inverse transform](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264idct_template.c) already clears the coefficient block or its DC slot. Avoid counting these twice.
* **Revisit selectively.** Alexander Strange's [2007 luma CBP experiment](https://ffmpeg.org/pipermail/ffmpeg-devel/2007-February/026872.html) used five MPlayer timings, dropping the highest, and found that inline timers could reverse the ranking. The present luma path uses direct bit tests to build four contexts. [Garrett-Glaser's Atom scheduling](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2011-July/039395.html) is a clue about dependencies, not a P6 speed prediction. The existing [CABAC trials](xodk/player/pentium3-trial/entropy/) and sampled instructions are stronger local evidence. Preserve the safe reader discussed by [Ronald Bultje](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2011-December/044753.html).
* **Partly explored.** [Niedermayer's 2010 proposals](https://ffmpeg.org/pipermail/ffmpeg-devel/2010-February/085175.html) cover half-pixel reuse, direct vectors and conditional cache filling. [P-skip](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mvpred.h) already avoids much generic cache work. B-skip and the [temporal scale](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_direct.c) must preserve both lists, slice edges and colocated-block rules. Test spatial and temporal cases separately.
* **Removed, then partly restored.** [Gamester17's 2005 Xbox request](https://ffmpeg.org/pipermail/ffmpeg-devel/2005-September/005490.html) anticipated this ISA gap. Andreas Rheinhardt explains the later [qpel](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2022-June/132807.html), [DSP](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2022-June/132794.html) and [intra](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2022-June/132789.html) removals. [Checked parent sources](xodk/tests/playback/dispatch/history.csv) show why a bulk transplant is wrong. One obsolete prefetch used AMD instructions, one half-pixel path permitted approximation and the HEVC removal is unrelated. Fifty-one populated intra entries still reach scalar code, yet the old Fast sample has just 88 named intra hits. Normal deblocking needs separate attribution. Some weight callbacks with C names already execute MMX extensions.
* **Unresolved.** Of 1,984 guarded emulated luma/chroma invocations, 1,974 executed a single EMMS. No directly sampled EMMS in the older profiles establishes its cost. A paired routine would have to contain all MMX work within a safe boundary and beat the existing fused implementation in actual playback. Never defer EMMS through code that may use x87.

## Direct B prediction and spatial skip

Journal 32, **diagnostic only**. In the older 720p24 packets 600–950, two I packets accounted for 113 ms of excess time, P pictures 1,979 ms and B pictures 1,171 ms. [Direct input to implicit prediction](xodk/tests/playback/pair/README.md) can avoid writing and reading a second predictor when both luma and chroma land on complete source samples. Preserve list identity, padding, weights and signed rounding. [Spatial B-skip](xodk/tests/playback/spatial/README.md) uses agreement of neighboring reference indices and MMXEXT medians to avoid generic cache population. A skipped macroblock in the **codec syntax** must still be predicted and displayed. No decoded picture may be thrown away. In the first host Bunny comparison 815,019 of 1,123,766 such blocks qualified. Recreate the four-mode diagnostic at fixed pitch and use the reversed order in the recipe. Only matched compressed-packet trials can show whether the extra guards pay for themselves.

## Motion-vector-triggered H.264 prefetch

Journal 33, **diagnostic only**. The [six schedules](xodk/tests/playback/early/README.md) compare the linked late hints, no reference hints, early luma, early planar, early planar suppressing overlap with the preceding block, and coded-only early luma combined with the old schedule. The last-neighbour filter keeps metadata only. It avoids a second reference image. Insert after motion derivation in CABAC and CAVLC, before coefficient parsing, with separate skip handling. No extra reads on unvalidated frame addresses. For odd luma origins, derive the chroma endpoint from its own rounded coordinates. A boundary case at x=49 followed by x=64 caught an earlier off-by-one hint decision.

Host bytes agreed over 3,480 pictures per mode. Corrected i686 address checks passed 65,536 cases. The deduplicated version emitted 56–57% fewer hints than the early planar version in three Fast fixtures. A [trace-driven model](xodk/tests/playback/early/footprint.csv) has no instruction throughput, bandwidth or coefficient contention. It can rank hypotheses but cannot establish a performance win.

## Encoding choice as a controlled variable

[Scene weighting](xodk/tests/playback/zones/README.md), journal 34. Dense credits used about ten times as many inter-frame symbols as an easy 18-second comparison at Q3. Keeping most pictures at Q3 and switching bounded zones at common intra pictures cut the total inter-symbol count from 514.82 to 425.62 million. Every packet and visible frame passed the corresponding original checks. Reject the first mux with incorrect final AAC duration. Keep this offline library experiment separate from real-time decoder gains and live YouTube.

## Independent HDMI count without an instrumented build

Journal 35. [Read existing donor labels](xodk/tests/playback/labels/README.md) independently from the saved HDMI picture. First verify the classifier against Q4 and Q5, then compare complete label transitions on the measured build. Across five Cam Link recordings, 3,650 of 3,650 complete picture intervals matched the hardware receipt, including the networking stalls. A camera timestamp check based only on MP4 packet duration missed a 230 ms audio hole. Comparing each block's actual PCM length exposed it. Treat sound separately.

## Predict motion reads while coefficients are still being decoded

Journal 36. [Part 2 locality study and build instructions](xodk/tests/playback/mvearly/README.md) and [evidence](xodk/tests/playback/mvearly/RESULTS.md). This adaptation of [Han Chen's MPEG-2 work](https://www.cs.princeton.edu/techreports/2003/675.pdf) uses the right edge of a validated predictor. In a raster scan, the preceding predictor often touched the left edge already. In the 198 s Sintel window, the leftmost and rightmost pixels of coded rows accounted for 8.6% and 86.1% respectively of lines unseen in the previous eight macroblocks. This is a software locality calculation. Cache misses, time in the display loop and sustained frame rate require separate measurements.

Host validation compared 3,102 complete pictures per variant and checked the requested addresses against actual reference buffers. Preserve FFmpeg's edge emulation and the direct-surface layout. A second tiled copy would cost about 52.7 MB/s in active pixel transfers on the Tears of Steel example before padding. The best predicted reduction in recently unseen lines was equivalent to just 6.95 MB/s in one chase window. **Diagnostic** pending physical comparison against both the original and disabled hints.

## Full-film evidence can overturn an average

Journal 37. At Q3 [Sintel](xodk/tests/playback/movies/README.md#sintel-q3-highlights-the-audio-gate) delivered 21,312 pictures twice on the same regular-kernel instrumented build. Disk reached 24.0002 fps with 53.39% busy, LAN 23.9827 with 57.15%. A complete picture count and good average coexist with 640 ms of unfilled LAN mixer requests. The worst five seconds averaged 22.93 fps with no CPU idle time. Use aligned windows and actual mixer counters alongside [HDMI evidence](xodk/tests/playback/movies/excerpts.csv).

## One MMX state transition for two chroma planes

Journal 38. [Pair Cb and Cr interpolation](xodk/tests/playback/uv/README.md) on simple progressive H.264 4:2:0 predictions with a 16x16 luma block. Coefficients, phase, pitch and the final EMMS are shared. No x87 is allowed inside the combined MMX path. Integer put stays on SSE1. Preserve the independent edge-buffer path and all parser and reconstruction checks.

[Complete macroblock replay](xodk/tests/playback/uv/report/linked.csv) on the Pentium III instruction model showed both the payoff and the cost. Direct weighted cases saved 81.6 instructions on average, but weighted 16x8 fallbacks cost another 68. The full pair adds 7,712 code bytes. Host correctness passed 16,384 helper checks and 4,096 macroblocks plus 1,024 paired linked replays. **Experimental** until timed on physical silicon. Instruction counts alone omit cache and state transition latency.

## Where the full movie loses time over LAN

Journal 40. [Pair the original MP4 offsets and the physical display records](xodk/tests/playback/lan/analysis.md) on the regular kernel. Big Buck Bunny Q3 lost 439 net refreshes over LAN relative to the same bytes locally. The 420–452, 539–570 and 582–608 second intervals added 24, 227 and 188 refreshes. The three losses add up to 7.317 seconds. Compare the software clock's 7.328 seconds and the mixer's 7.339. Sintel Q3 lost 38 refreshes, with 36 in 840–875 seconds. In each run the server completed a single full transfer between two short requests. Maximum demux duration of 11 ms includes processing. It does not measure a socket call.

The [19-second CPU comparison](xodk/tests/playback/lan/timing/windows.csv) explains why buffer size alone is a weak bet. Even if all extra fetches could run in previous slack, [10 MiB extra](xodk/tests/playback/lan/timing/sensitivity.csv) would shift only about 0.46 CPU seconds of a 3.318 second excess in the densest Bunny comparison. Sintel's 0.513 second excess is much closer. Larger reads also consume memory that would otherwise hold decoded pictures. [Reader experiments](xodk/tests/playback/lan/README.md) separate waiting, batching, priority and idle-time refill. Host validation and physical baseline only.

## A finite queue changes which interval matters

Journal 41. [Budget model and reproducible results](xodk/tests/playback/capacity/README.md). The older unprofiled RAM replays delivered more pictures per second on average than either source required. An unlimited-credit model lets the easy opening pay for stalls tens of seconds later. With the Fast player's ten-picture ceiling and perfect refill, a uniform decoder still needs +23.13% on the harder 24 fps trace and +8.66% on 25 fps before considering other player work. Charge two illustrative milliseconds per packet and those figures rise to +29.10% and +14.24%. These are trace estimates. Watch the densest interval and the source actually presented when judging a new decoder.

## Same console and quality setting, three different workloads

Journal 42. [Tears of Steel Q3](xodk/tests/playback/movies/README.md#tears-of-steel-q3-passed-both-transport-checks) passed local and LAN at 1280x572p24, including the peak. The same XBE and 720p output also passed local 1280x546p24 Sintel and full-height 1280x720p30 Big Buck Bunny. Both of those failed the LAN audio gate. Content, height, frame rate, peak demand and delivery path belong in a recommendation. Six consecutive natural completions support the lifecycle repair, subject to the separate clean-title tests.

## Stock RAM guest, smaller lookahead

Journal 43, **isolated xemu only**. [Measured controls and replay](xodk/tests/playback/compact/README.md). With 64 MiB and 720x480 output, hold up to sixteen video packets compressed while fetching audio. Limit decoded pictures, refill audio early and reuse page-backed picture buffers. In the matched eight-open sequence, the lowest sampled free memory changed from 68 KiB to 1,940 KiB, with 158 to zero sampled SDL empty transitions. Compressed lookahead alone reached 1,516 KiB and three empty transitions. Both picture counts were 2,040 through natural EOF.

[Six combined boots](xodk/tests/playback/compact/boots.csv) covered 38 opens, 32 seeks and 16,704 renderer handoffs over 14 uninterrupted runs. Wider coverage found 16 empty transitions and a low of 1,144 KiB. Keep this out of default builds. The guest does not measure physical Xbox speed or scanout. The [standalone patch](xodk/tests/playback/compact/clean/README.md) was smoke tested with a diagnostic outer application. A real stock console and a complete ordinary image remain untested.

## Keep two MPEG-4 coefficient decisions in registers

Journal 44. [Paired run-level lab](xodk/tests/playback/dense/README.md). The earlier OXOS control spent 1,591 of 6,011 samples inside the coefficient decoder. Preserve the safe bitreader and FFmpeg fallback when the bounded two-token path cannot finish the block. The candidate uses the original scan order, cursor and signed reconstruction. It saves 28.38% of executed instructions and 44.82% of explicit reads over the preceding signed reader on the captured 36,039 inter blocks. Push/pop instructions increased by 51.35% and the table adds 66 KiB on a CPU with 128 KiB L2. Replaying instruction counts cannot resolve the resulting P6 timing tradeoff.

All 173,895 picture hashes passed using the host model. Independently check the 32-bit instructions against the original parser, including the cursor, escapes, quantizers and bounds. Keep the model, native i686 block tests and full physical playback evidence distinct. No deployment decision follows from a host timer.

## Historical designs worth keeping separate

| Prior work | What transfers to Omega | Decision |
| --- | --- | --- |
| [MPlayer stream cache](https://github.com/pigoz/mplayer-svn/blob/master/stream/cache2.c), MPlayer team | Keep some recent bytes, wait for small forward gaps, reconnect for large seeks. Each use of RAM competes with the decoded queues. | **Partly explored.** Retain the [bounded reader](xodk/tests/playback/readahead/README.md). Measure backwards hit rate before spending more on history. A larger cache cannot remove the CPU cost of receiving every byte. |
| [MPlayer autosync](https://manpages.debian.org/bookworm/mplayer/mplayer.1.en.html), [VLC audio output](https://github.com/videolan/vlc/blob/3.0.x/src/audio_output/dec.c), [LAV Audio delivery](https://github.com/Nevcairiel/LAVFilters/blob/master/decoder/LAVAudio/LAVAudio.cpp) | MPlayer can smooth delay feedback. VideoLAN compares the intended audio time with estimated device output. Hendrik Leppkes and the LAV contributors use a window of jitter samples to decide when to correct persistent timing errors. | **Partly explored.** The estimated APU lead and [independent HDMI timelines](xodk/tests/playback/labels/clock.md) separate sustained offset from a lost buffer. Do not steer the media clock by a raw capture offset. Smoothing cannot supply 352,256 missing stereo sample frames. |
| [VideoLAN's VLC FFmpeg integration](https://github.com/videolan/vlc/blob/3.0.x/modules/codec/avcodec/video.c) | Validate pitch and address alignment and use AVBuffer release callbacks to transfer ownership. | **Implemented experimentally.** The [NV2A ring](xodk/player/pentium3-trial/ring/README.md) also needs a GPU fence and cache visibility. A CPU reference count alone cannot prove a texture is safe to reuse. |
| [TCPMP history](https://github.com/Erikhht/TCPMP/blob/master/changelog) | Gábor Kovács and contributors specialized motion compensation and display for handheld hardware. | **Different ISA.** XScale and Wireless MMX code cannot run as x86 MMX. The transferable idea is specializing measured motion operations while retaining portable fallbacks. |
| [Shau-Yin Tseng and Tien-Wei Hsieh, ICME 2006](https://www.cecs.uci.edu/~papers/icme06/pdfs/0001073.pdf) | Short common H.264 CAVLC patterns can reconstruct a block, and a second lookup can resolve a longer code. | **New for CAVLC.** Verify the target's entropy mode and collect pattern frequencies first. Large tables must earn their L2 footprint. The [signed Part 2 reader](xodk/tests/playback/dense/README.md) uses a different codebook and fallback. |
| [Kyu-Yeul Wang, Byung-Soo Kim, Sang-Seol Lee, Dong-Sun Kim and Duck-Jin Chung, 2011](https://doi.org/10.1587/transinf.E94.D.895) | Decode several CAVLC run-before symbols together in dedicated logic. | **Inapplicable as a CPU speed estimate.** A variable-amount advance still depends on the preceding result on P6. Measure complete blocks, including register saves, reverse scan and escapes. |
| [Detlev Marpe, Heiko Schwarz and Thomas Wiegand, 2003](https://iphome.hhi.de/marpe/download/cabac_ieee03.pdf) | CABAC context selection and arithmetic state evolve as coded binary decisions are consumed. | **Partly explored.** Keep safe arithmetic refills, compare the [linked dispatch](xodk/tests/playback/dispatch/README.md) and profile real streams. The paired VLC predictor cannot be inserted in a CABAC stream. |

These are design comparisons and credit for ideas. The research summaries add no player code from those projects. The individual test directories retain the notices for actual code adaptations.

## Earlier hints cost more than they saved on H.264

Journal 46, physical follow-up to 33. [Two 1,100-packet runs per schedule](xodk/tests/playback/early/physical.md) retained the existing 1,408-byte luma pitch. Removing the old hints cost 2.43% and 4.23% at 24 and 25 fps. Issuing validated three-plane hints before coefficients cost 8.11% and 9.41%. Even with fewer hints, preceding-block suppression cost 9.03% and 10.46%. Both orders favored the control. The useful transfer from Chen's study was the placement experiment and its controls. Keep the tested early schedules disabled. Fewer modeled line requests did not predict a throughput gain.

## Shorten inactive NV2A texture lifetimes

Journal 47. The three-set renderer already overlaps reads with the GPU. At high decoder lead, inactive sets can pin two of thirteen slots unnecessarily. The [opt-in experiment and sources](xodk/tests/playback/lease/README.md) retain the current redraw reader, check all three planes and only release inactive references after fence retirement. There is no busy wait and no change to queue length. Keep fallback uploads.

The SDK-source harness replayed delayed completion, wrap, rebinding and failure cases. [Matched 128 MiB xemu guests](xodk/tests/playback/lease/guest/README.md) showed 222 → 160 copies for 480 distinct 720p24 H.264 chart PTS at SD output, with matching paused pictures after seeking. On the physical baseline, both difficult LAN windows in Big Buck Bunny Q3 already had zero slow draws. Test an easy opening for reduced copying and CPU cost separately. No evidence yet for promotion or an SDK defect.

## An eliminated EMMS can still lose

Journal 49, follow-up to 38. [Two ordered Xbox comparisons](xodk/tests/playback/uv/physical.md) show paired UV alone cost 0.55 and 0.54 ms per 720p picture. The measured device favored the original dispatch on both titles. Spatial skip alone gained 0.15 ms at 25 fps over 1,100 packets but increased the worst accumulated deficit on both sources. Exclude the new paths. Retain the guarded host comparisons and explicit x87 checks.

## Can we move LAN processing into quieter scenes?

Journal 50. The [bounded lead model](xodk/tests/playback/lan/prefill/README.md) uses six real Q3 trials. The 128 MiB console can trade memory for time, provided a queue actually drains during the peak. Shifting a MiB of work worth 46 ms is a scenario derived from paired runs. It does not measure TCP or checksum CPU in isolation. In this scenario Big Buck Bunny needs at least 97 MiB extra and still misses some individual seconds. Sintel needs 13.98 MiB extra. A 12 MiB total buffer could be competitive on Sintel with a modest receive-cost reduction. Retaining decoded audio lead and testing packet coalescing come before simply increasing capacity. Tears of Steel passes without extra lead. The host solver passed 360 exhaustive checks. These are scheduling estimates, separate from hardware results.

## Real overlap need not justify a second layout

Journal 51. Chen's [dissertation, chapter 3](https://www.cs.princeton.edu/techreports/2003/675.pdf) suggests retaining references in small tiles. In a new [replay of the real requests](xodk/tests/playback/tiles/README.md), reusing unions of shifted rectangles covers roughly 36% of eligible signed intermediate pixels as whole rows. This improves on whole-key matches but requires a second representation. At 25 fps the 32-byte-line model rises from 102.38 to 526.66 MB across the prefix. Even omniscient store suppression with free metadata adds 215.54 MB. These are modeled bytes, not PMU measurements. Reject an eager tile shadow and plane-wide interpolation cache on current evidence. Keep within-call reuse and a linear GPU-compatible surface.

## How much can selecting the best routine save?

Journal 52. [Implicit weighted inputs plus B-skip](xodk/tests/playback/spatial/physical.md) gained 0.41% / 0.69% overall at 1344 pitch. They regressed the hard 24 fps window by 0.40%. Keep experimental. An unrealistic selection of the cheapest observed time for each packet **across 28 timed passes per source**, under identical input hashes, still needs 20.82% / 4.21% more throughput to hold a ten-slot deadline in the model. These values describe this set of Fast traces, not a silicon limit. No ordinary player gets that free switching or zero audio, delivery and GPU overhead.

## Reduce the receive cost without weakening validation

Journal 53. The original lwIP checksum loops over pairs of bytes. [The isolated carry-chain experiment](xodk/tests/playback/lan/checksum/README.md) uses aligned, bounded 32-byte groups, a stock fallback and an optional hint. The paired Q3 workload adds 53.11 ms of CPU busy per MiB across all routes combined. The 46.14 ms/MiB number is specific to the dense late Bunny interval. Only part of either difference can be checksum work. Host i686 comparisons with the actual stock SDK object passed. [Five build identities and related issues](xodk/tests/playback/lan/checksum/controls.md) keep stock algorithm, position and prefetch controls distinct. Await device results before any upstream recommendation.

## Locate waits between YouTube fragments

Journal 54. [Native stream experiment](xodk/tests/playback/stream/README.md). A video packet can be late because the next TLS range is pending, rather than because reconstruction of that packet was slow. Time the wait separately from transfer, mutex contention, parser setup and async launch. Keep the one-at-a-time network fix from checkpoint 03. The host lane harness verifies exact synthetic packets and destruction with workers outstanding. A separate scheduler experiment changes decoder priority and audio lead without changing the network. Unproven on the device at this checkpoint.

## A near-perfect playback rate still misses whole seconds of sound

Journal 55. [Big Buck Bunny Q4](xodk/tests/playback/movies/README.md) passes the full local screen on the same image as Q3. On LAN the rate increases from 29.6585 to 29.8695 fps, and mixer loss falls from 7.339 to 2.795 s. The capture agrees with a slowdown even without timestamp gaps. Keep the sound gate independent of the picture count and average rate.

## Sintel's LAN boundary

Journal 56. [Sintel Q4](xodk/tests/playback/movies/README.md) restores the 640 ms of checked sound missed at Q3 on LAN. Both 888 s Q4 runs pass all single-run movie screening gates, with zero empty queues. LAN still uses almost the entire CPU for five seconds. Q4 is eligible for a repeat, with the caveat of 1280×546 source geometry.

## Finish the six Q4 full-film trials

Journal 57. [Full runs](xodk/tests/playback/movies/README.md). The same 1280×572 movie passed at Q3 and Q4. The latter reduced LAN CPU busy from 61.28% to 56.80%. Across Q3 and Q4, all twelve complete movies ended normally, with nine passing every screening gate.

## Find a 64 ms audio deficit inside a 29.998 fps run

Journal 58. [Full runs](xodk/tests/playback/movies/README.md). Big Buck Bunny Q5 over LAN reached 29.9976 fps with 99.974% nominal holds. Three missed mixer buffers disqualify it. The 586–605 s challenge alone would incorrectly pass. Include the earlier section near 561 s in any receiver trial.

## Measure the reserve from Sintel Q5

Journal 59. [Full runs](xodk/tests/playback/movies/README.md). Q4 is the best passing LAN quality for this Sintel source. Q5 provides more CPU reserve. Keep the measurements tied to this particular 1280×546 encode.

## Complete all eighteen full-film trials

Journal 60. [Full runs](xodk/tests/playback/movies/README.md). Eighteen physical trials ran for 13,550 seconds in the measured player. Every local run delivered perfect phase and zero mixer shortages. Five LAN runs passed. Four failed the sound gate, with one of those also falling below target speed. All pictures arrived and no disconnect was recorded. The demux timer cannot exclude a transient wait on the asynchronous receive worker.

## Independently verify the complete ordinary Release movie

Journal 62. The [full Cam Link capture analysis](xodk/tests/playback/release/ordinary.md) used the `c69260c1` build at `9dd70f663995`, without any counters, overrides or profile sampling. Every one of 19,037 source labels appeared. All 19,035 fully observed interior intervals lasted two refreshes. No timestamp discontinuity or deep mute was detected in comparable active windows. The independent sound offset moved 17 ms. Absolute synchronization remains uncalibrated. All eight seeks landed and advanced across two local and two network launches. Three of the four measured disk seek times exceed one second. No production release decision follows from the smooth complete film alone.

## Keep counters separate from profiler overhead

Journal 63. The [measured Release replay](xodk/tests/playback/release/ordinary.md#independent-cost-of-the-counters) independently confirmed every one of 19,035 interior HDMI intervals against the scanout records. The ordinary player has 1,392,640 fewer bytes preloaded. Neither version lost a visible picture. The sampled image had no mixer or APU deficits, with 73% whole-run CPU busy. An exact CPU penalty cannot be derived from the ordinary player's 30 fps cap. Retain the separate OXOS comparison.

## Seek recovery needs its own cadence check

Journal 64. With a [shorter disk preroll](xodk/tests/playback/labels/seek/README.md), all four seeks advanced within 937 ms at the receiver. Eight of the first 116 measured intervals lost their two-refresh cadence, versus none in either control. A separate 91% seek timed at 451 instead of 685 ms inside the player with a perfect late interval. The latter test misses the poorer recovery at 68% and 88%. Leave the threshold opt-in.

## Measure the receive checksum in complete playback

Journal 65. The [lwIP substitutions](xodk/tests/playback/lan/checksum/physical/README.md) saved seven short mixer blocks in the first matched Q5 tail trial. The largest measured improvement in Q3 throughput was 0.83% with the same 17-slot budget. The hinted implementation retains all checksum checks. Keep both the original library and the re-linked stock control available. No network fix or sustained playback pass follows from this evidence.

## Compare three different ways to handle the same dense scene

Journal 68. The [regular-kernel LAN comparison](xodk/tests/playback/lan/tuning/README.md) improved the 570-picture Q3 window by 0.9–1.0% with paired VLC and by 1.44% with receive batching. Motion-vector prefetch was inconclusive. The two reader variants differed by one refresh and the fastest candidate still missed more than three seconds at the mixer. The control remained between 25.44 and 25.48 fps in this bracket.

## Separate kernel, sampling and cache observations

Journal 69. The [paired OXOS comparison](xodk/tests/playback/lan/profile/README.md) with a 17-slot queue measured 25.440 fps on the regular kernel, 24.902 with OXOS and 23.692 with seven seconds of CPU sampling in the stress interval. Coefficient paths represent 926/3,511 leaf samples. HTTP and AVIO copies warrant more attention than the single observed checksum leaf under this kernel. Keep the [ordinary HDMI comparison](xodk/tests/playback/release/ordinary.md) separate.

## Separate native provider availability from the decoder limit

Journal 70. A [numeric status observer](xodk/tests/playback/stream/status.md) placed the failed 720p selections before any stream was available. The 480p30 service response on the final request required login. End live testing. There is no new streaming throughput result. Retain [FourthTube's attribution](xodk/tests/playback/stream/README.md) and the distinction between previous direct playback, this availability failure and the in-memory throughput bound.

## Put a number on the remaining presentation opportunity

Journal 71. With [matched 720p24 H.264 charts](xodk/tests/playback/charts/README.md), the regular Xbox showed all 1,440 High pictures on both paths. Each run took over 65 s for one minute. Even a hypothetical removal of all measured draw time leaves 5.14 s of disk deficit and 5.59 s on LAN. Constrained Baseline held all 479 interior intervals in phase on both paths over its short 20 s chart. Neither proves a real H.264 feature pass.

## Return idle surface references after their GPU fence

Journal 72. [Physical surface retirement](xodk/tests/playback/lease/physical.md) reduced draw time for the first 600 local Q3 Bunny pictures from 992.722 to 594.436 ms, with the same 17-picture limit and 13 slots. The short High chart needed four fewer copies and still missed 1.323 s of mixer audio. Both modes returned cleanly after EOF and a physical Stop. The bank counters attribute the copies to unmatched pictures. Investigate longer ownership stress before using this by default.

## Combine three small regular-kernel improvements

Journal 73. [Identical LAN sources, paired queue limits](xodk/tests/playback/lan/combined/README.md). The 720p30 Q5 Bunny stress windows both achieved 30 fps and no short mixer reads with paired coefficient decoding, early escape handling, batched receive and the checked carry chain. Matched control seeks lost 448 and 363 ms. Q3 improved 25.44 to 26.47 fps. The combined Sintel Q3 tail restored normal hold lengths but still lost 64 ms of audio and included a long demux call. Keep this a separately identified candidate.

## Reproduce the three substitutions without playback hooks

Journal 74. The [clean combined build](xodk/tests/playback/lan/combined/ordinary.md) begins with an exact 17,263,104-byte code-section reproduction. Keeping the output basename stable mattered even with identical compiler inputs. The uninstrumented candidate `81996438` passed the HTTP layout and checksum path guards. Hardware acceptance is a separate step.

## Finish Big Buck Bunny Q5 over direct LAN

Journal 76. [The full measured replay](xodk/tests/playback/lan/combined/full/README.md) on `dc2881a7` improved five uneven holds to zero and 3,072 missed mixer frames to zero. All 19,037 source pictures were present, with 2,247 HDMI intervals independently matched across three excerpts. The CPU still spent at least five seconds saturated. One complete regular-kernel pass qualifies this candidate for further review.

## Verify the difficult section without the measurement image

Journal 78. [Clean Q5 Cam Link evidence](xodk/tests/playback/lan/combined/ordinary.md#regular-kernel-physical-confirmation) on `81996438` confirms 3,043 consecutive labels and 3,041 two-refresh intervals ending at the last source picture. All 202 HDMI sound windows matched. A 2.75 ms progress change and a clean deep-mute screen support the tail. The complete movie used `dc2881a7`, so this pair does not certify a clean full-film run.

## Close the physical session

Journal 79. [Morning report](PLAYBACK-MORNING.md) distinguishes passing media from release acceptance. The regular-kernel installed image matched its original digest. The temporary title was removed after an ownership audit. Keep diagnostic UTC correction separate from normal startup. Dashboard time was stale again after reboot, so investigate persistence independently of the parsed YouTube status.

## Recheck the observation sets offline

Journal 80. [LAN evidence verifier](xodk/tests/playback/lan/combined/ordinary.md#check-the-observation-tables-offline) links the control, full replay and clean tail by digest. Its seven negative cases include substituting the wrong executable and overstating tail coverage. Use it alongside the 18-film audit.

## Keep the private Beta 2 improvements separable

The short Git IDs in this section refer to the local candidate branch. Only its documentation and selected numerical results are included here.

Follow the [January 1 journal](PLAYBACK-JOURNAL.md#93--reproduce-the-outage-with-the-movie-player-idle) and [frozen image report](BETA2-CANDIDATE.md) for full hashes, workload and field limits. All figures here use the 733 MHz original Xbox with 128 MiB. Profile builds do not set acceptance numbers.

| Technique | Evidence and decision |
| --- | --- |
| Guard descriptor publication, `1c988949e3` | XODK 0.1.16-BETA could retire the NIC descriptor between count publication and VALID. Follow its own shared-card interrupt guard for count, VALID and kick. [Standalone traffic](xodk/tests/network/bulk/RESULTS.md#eliminate-omega-and-file-io) reproduced two early completions then zero, without Kodi. [FTP](xodk/tests/network/bulk/RESULTS.md) showed three then zero. Keep the narrow versioned fix and [XODK candidate](XODK-UPSTREAM-CANDIDATES.md#transmit-descriptor-ownership). Neither transfer corruption nor the specific long outage was necessary to expose this race. |
| Gate post-seek prefill by indexed sample density, `24f10dd849` | Reuse the MP4 sample index for a bounded local decision. Three moderate Q3 landings gained 217–293 ms. The dense landing stayed near 1.1 s. All 610 measured holds passed in the Release. Earlier lower dense thresholds disturbed cadence. Discarded priority and GUI changes. This is Omega policy. |
| Split APU and capture delay from app timing, `79de30144c` | Two static voice and frame latch probes measured about 53 ms of shared offset. The candidate movie measured 62 ms raw, about 9 ms relative. Keep both values and the underlying assumptions. No global delay adjustment. |
| Check missed alignment windows, `acb04848ce`, `9afc9cd7cb`, `5b3fd5b231` | Stable audio windows hid real pauses. Follow waveform steps with independent spatial scoring. The second Sintel LAN run held one image 850 ms against 33 ms locally. A concurrent TCP retransmission burst and pause in write completion narrow the next investigation. Keep the frozen HTTP reader until the network and memory trade can be measured separately. |

## Upstream and historical review map

Snapshot reviewed January 1, 2027. Treat tips as discovery points. Verify the selected build, diff, license and actual runtime path before attributing a result or adapting code. [Issue 116](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/116) owns this ledger. [Issue 117](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/117) orders the work. These leads confer no benchmark result.

### Prior art and comparison controls

* **MPEG-2.** See [Chen’s staged measurements](#reference-traffic) and the authors’ original sources above. A 933 MHz Pentium III with an AGP overlay differs from unified Xbox memory. The original advantage came partly from overlapping output. Modern Omega already overlaps reconstruction and display. Count that saving once. Actual [early AVC prefetch](xodk/tests/playback/early/physical.md) and [Part 2 timing](xodk/tests/playback/lan/tuning/README.md) both argued against changing the default. Address checks, pressure and available overlap are hypotheses. The results alone do not isolate the cause.
* **FFmpeg.** Start with [dispatch history](xodk/tests/playback/dispatch/history.csv) and its parent blobs. Andreas Rheinhardt removed legacy paths in 2022. Credit original kernel authors separately, including Michael Niedermayer, Loren Merritt and Daniel Kang where the headers identify them. Preserve the [linked notices](xodk/player/codecs/README.md#attribution). Read [the prior proposals](#what-the-linked-decoder-actually-selects) before trying another bulk restoration. Keep the exact transform as an oracle even for [sparse DC](xodk/tests/playback/idct/README.md). P6 instruction scheduling and profile-guided layout remain leads only where current machine code and samples justify them.
* **Xbox history.** [Gamester17’s 2005 request](https://ffmpeg.org/pipermail/ffmpeg-devel/2005-September/005490.html), [archived XBMC HD support](https://kodi.wiki/view/Archive:XBMC_9.04_point_release) and [David Teirney’s 2008 AVC test](https://dteirney.me/post/2008-07-06-xbmc-on-xbox-definitely-too-slow-to-play-h264-content/) predate Sunflower. Verify the actual Xbox release, file edition, clock, audio and debug settings. Avoid speedup ratios between unmatched films. For [Atlas phase 3b](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/120), treat [magnet and the quoted PVRBlog report](https://www.elotrolado.net/hilo_que-peliculas-de-alta-definicion-reproduce-el-xbmc-de-la-xbox_886435), [BuZz](https://www.xbmc4xbox.org.uk/forum/viewtopic.php?p=39577) and [the 2022 discussion](https://www.reddit.com/r/originalxbox/comments/x90zv2/) as recipe leads. The forum and Reddit references come from #120. Access was limited during this audit. Verify the original posts before citing settings. Separate historical target bitrates from measured peaks.

### Sister projects and upstream owners

| Owner and snapshot | Review before testing |
| --- | --- |
| [XBMC4Xbox Redux](REDUX-PARITY.md), Antony / antonic901 and Team XBMC | [4.0.0](https://github.com/antonic901/xbmc4xbox-redux/releases/tag/4.0.0) resolved to `0f28f13d7d`. Record the actual release XBE and profile. [Master](https://github.com/antonic901/xbmc4xbox-redux/tree/f44f564c34c97bc66da59fed08035ac9a71c380f), the earlier parity pin and the release differ. Inspect [data-cache-core-backport](https://github.com/antonic901/xbmc4xbox-redux/commit/23e876bd6e085ee29a4cfddf9910951e254ff7a4), [improve-texture-handling](https://github.com/antonic901/xbmc4xbox-redux/commit/2c3130f8e193061bc2b1b1e088614e1117af7c32) and [thread sampling](https://github.com/antonic901/xbmc4xbox-redux/blob/8d587df1f0df297c991e298893198197a4cf5c1e/xbmc/threads/platform/win/ThreadImpl.cpp#L162-L199). [Merged PR 281](https://github.com/antonic901/xbmc4xbox-redux/pull/281) describes Python 3.15.3 on their legacy build. It establishes no interpreter support in Omega. |
| [Kodi4Xbox](KODI4XBOX-PARITY.md), [XBMC4Gamers](XBMC4GAMERS-PARITY.md), [XBMC-Emustation](XBMC-EMUSTATION-PARITY.md), [ES-DE](ES-DE-PARITY.md) | [Kodi4Xbox master](https://github.com/xbmc4xbox/kodi4xbox/tree/a3c61bf10581abd8134e575171d55220882ef0c4) is the parallel NXDK port. Use Rocky5’s work for console game management and emulator integration, ES-DE for discovery and repair, [Windows Omega](OMEGA-PARITY.md) for the interaction model. Keep [credits and licenses](LICENSE-CREDITS.md) with each adaptation. |
| [Sunshine-client](https://github.com/SunshineStream/Sunshine-client/tree/3cc962e520308744e377399da969ba62b331c9ae), GPL-3.0 | The former Moonlight-XboxOG URL resolves to the same GitHub repository. Check historical revisions separately. ReenigneArcher’s merged [#365](https://github.com/SunshineStream/Sunshine-client/pull/365), [#395](https://github.com/SunshineStream/Sunshine-client/pull/395), [#403](https://github.com/SunshineStream/Sunshine-client/pull/403) and [#407](https://github.com/SunshineStream/Sunshine-client/pull/407) cover packing, SDK migration, overlay state and dependencies. The open draft [#400](https://github.com/SunshineStream/Sunshine-client/pull/400) on `codex/xbox-yuy2-packing` at `76ac243112` still needs independent checks. |
| [XbFoundry XBDK](https://github.com/XbFoundry/xbdk/tree/f080f1997d7832a8c7190efd3e1a7f9e5ea6c783), fork of NXDK | ReenigneArcher’s merged [#7](https://github.com/XbFoundry/xbdk/pull/7), [#13](https://github.com/XbFoundry/xbdk/pull/13), [#27](https://github.com/XbFoundry/xbdk/pull/27), [#28](https://github.com/XbFoundry/xbdk/pull/28) and [#71](https://github.com/XbFoundry/xbdk/pull/71) inform FFmpeg packaging, receive loss, CPU framebuffer retention, x87 tests and SDK ancestry respectively. Check each component’s license. Review development heads, [closed alternatives](https://github.com/XbFoundry/xbdk/pulls?q=is%3Apr+is%3Aclosed) and [client drafts](https://github.com/SunshineStream/Sunshine-client/pulls) again before phase 2b. |
| [NXDK tracker](NXDK-UPSTREAM-CANDIDATES.md) and [XODK tracker](XODK-UPSTREAM-CANDIDATES.md) | Zach’s [steady clock #13](https://github.com/XboxDev/nxdk-libcxx/pull/13) and Koos’s [bulk fread #64](https://github.com/XboxDev/nxdk-pdclib/pull/64) were open. Help those efforts before duplicating work. Separate XODK [dev-main](https://github.com/kooscode/xodk/tree/73bf6a9940cf0a76b17a0f6b482baedf769b0734) from the SDK pin. Prioritize a standalone OXOS heap-walk control and independent TX reproducer. |
| Windows Kodi and FFmpeg | [thexai’s adaptive FileCache rate](https://github.com/xbmc/xbmc/pull/24640) merged upstream. Trace whether the active Xbox reader reaches it. Only after comparisons vary rate while keeping capacity and batching fixed. Review [garbear’s RetroPlayer tag `retroplayer-21.3-20251031`](https://github.com/garbear/xbmc/tree/878e83864a935f5dc29fd917a4f00a2618b48d5b) separately for Play. For FFmpeg isolate the 128 KiB signed table from the empty-block bypass. Require FATE, bit-consumption, malformed-input, sanitizer and unpaced cross-CPU results. |

**Existing Omega technique versus proposed safeguard.** [Omega’s YUY2 packer](port/xbmc/cores/XboxYuy2Pack.h) already processes eight pixels with MMX and MOVNTQ, has a smaller tail loop, and finishes with EMMS and SFENCE. Sunshine #400 adds an aligned destination route with fallback in its own renderer. Its reported 1080i MPEG-2 result of 258 to 269 frames out of 270 is a short client observation pending physical confirmation. For [#121](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/121) trace each caller, base and pitch alignment before non-temporal stores, compare padding, odd heights and even-width tails to scalar bytes, and verify x87 control-word restoration in all four rounding modes. Separate PVIDEO, YUY2 texture conversion and the direct planar path. Count received, decoded, submitted and externally observed frames separately. Keep live-stream latency, Opus and drop policy out of the movie rankings.
