# Local playback and memory in xemu

The 128 MiB guest passed the local playback controls. The 64 MiB guest reached Home with the same executable, but its 720p decoder, graphics and menu allocations competed for the last few MiB. These are emulator regressions. Timing and throughput acceptance belong to unprofiled tests on the original Xbox.

## Conditions and evidence

Each case started from a new copy of a disposable Xbox disk overlay and EEPROM. A separate XODK Dash launched the exact application read back from the guest. External inputs used only loopback FTP and RPC. The CPU configuration was Pentium III with the guest RDRAND extension. All test media came from local storage. No emulator image, credentials, generated application, video, RPC endpoint details or private file paths are needed to interpret these results.

The Windows xemu executable reported file version 0.8.140 and SHA-256 `440b66ce03462360147333d5680f86934c8a8a4c177e656ed84233b7d87a02ad`. All playback cases began with an identical disposable overlay, SHA-256 `6c8742a5d565253cbca3d1c804f9b04860536033dd20bac123b03eab5da60773`. Run `python verify.py` in this folder for offline consistency checks on the exported numbers. The checker does not replay guests or authenticate the original binary logs.

* [Guest identities](guests.csv) records the XBE SHA-256 and installed guest RAM. The QMP base-memory setting and Kodi total physical memory had to agree. All titles have the 64 MiB title-limit bit clear. The smaller guest changes actual emulated RAM. A display size is shown only when a marker recorded it.
* [Executable identity checks](abi.csv) compare the linked PE .text with each XBE at its virtual address and record the port's `xbox/xodk/tests/playback/lifecycle/verify_http_abi.py` result. The factory and implementation both use the 104-byte read-ahead layout throughout this matrix. This checks one known build hazard. No HTTP media is involved here.
* [Numbered fixtures](media.csv) lists the input dimensions and hashes. All are 20-second synthetic clips. The smaller controls use the same moving crop, per-picture identification stripe, two-channel 48 kHz audio and H.264 Baseline settings, scaled before encoding.
* [Tests](tests.csv) shows the exact order within each boot. A **stop** checks playback, pause, hold, resume, 45% seek and Stop. **short** stops soon after starting, **pause** stops while paused and **eof** plays through the end. Home and an idle player are required afterward. The earlier queue build has RPC observations only. The diagnostic builds also record worker returns and the first drawn MP4 timestamp after seeking.
* [Lifecycle records](lifecycle.csv) omit object and thread addresses. The original paired edges were checked by thread, owner and event name before removing addresses. The raw life log hash identifies the original input. Closing an empty player at open and again on destruction makes multiple close pairs normal. A callback.stop bracket can surround a conditional callback. The stop marker's first value is whether the player was active. The second is whether it was reopening.

The diagnostic MP4 worker returns (1,1) for a successful manual Stop and (1,0) for normal completion, followed by callback.eof and two empty picture queues. A return of (0,0) is an error even if the next RPC sample says idle. Failing the first GPU upload also fails the test. The MPEG-2 path has separate playback code and lacks the MP4 return and draw markers.

Free memory uses kernel available pages, in KiB. The host samples around controls. The added diagnostics take another sample after each video packet and count pending frame references across the decoder queue, timed queue and current handoff. These values exclude FFmpeg's internal reference pictures. They cannot determine largest contiguous space, heap fragmentation, overlapping references or exact allocation peaks. Data from a previous yt-res log inherited by the clones are excluded.

## Controls

On 128 MiB the earlier queue title passed six runs. The lifecycle diagnostic then passed seven, including an additional Stop while paused. The High-profile manual Stop retired 21 queued and 9 timed pictures. Natural completion retired zero of each. All three requested MP4 seeks drew 9,000 ms first. Seven worker, bookmark and audio lifetimes, six GPU releases and all 21 join/close pairs had matching end events. The test profile produced some SQLite library-query errors on returning to Home. The controls establish playback and cleanup only.

The same queue title on 64 MiB reported 8,312 KiB available shortly after reaching Home, compared with 67,952 KiB on 128 MiB. High-profile H.264 and Part 2 returned to idle before the first playback sample. The application log showed decoder errors -1094995529 and -12. MPEG-2 stayed at 0.103 s through a pause and resume and a later query, then responded to Stop. In a separate constrained run the MPEG-2 worker exited while the RPC clock remained at 0.082 s. The final guest was shut down with that trial incomplete.

On the 64 MiB lifecycle build, 240p24 and 360p24 Baseline completed the controls. A subsequent 480p24 attempt reported success via RPC but had a worker error and failed 65,536-byte allocations. The emulator later showed XODK Dash. All saved close edges paired. The same 480p input played to natural completion from a fresh boot with 3.46 MiB available at the lowest host sample. Avoid inferring a fixed resolution limit or a memory leak from one sequence.

## Isolating the SD graphics allocation

The display markers show a 720×480 output geometry. Even mode128, built with the 720p preference enabled, recorded 720×480 at both setup calls. That run passed all five local checks. The original port only applies its reduced GL allocations inside the 720-line branch. For this 64 MiB experiment that branch was extended to SD. It requested double buffering, zero depth and stencil and a 524,288-byte vertex staging area. The stock SDK supports all three. The tested 1280×720 inputs therefore establish source dimensions only. No emulator run here verifies HD scanout.

| 64 MiB guest | Home KiB | 720p24 High | 720p24 Part 2 | 720p30 Baseline |
|---|---:|---|---|---|
| SD, existing allocations | 7,792 | Worker failed, 64 KiB sampled low | Upload failed, 112 KiB | Upload failed, 908 KiB |
| SD, reduced GL allocations | 12,064 | Worker failed, 244 KiB | Failed after seek, 312 KiB | Failed after seek, 24 KiB |
| Reduced GL plus bounded queues | 11,936 | Worker failed, 104 KiB | Failed after seek, 140 KiB | Failed after seek, 84 KiB |

The GL change recovered 4,272 KiB at Home in this pair. It combines several settings. Individual savings were not isolated. The subsequent 480p24 test delivered 480 decoded and 480 drawn pictures with no reported late or overflow discards and 4,852 KiB sampled low. The same test with smaller queues logged 480/480 and 5,236 KiB.

The queue variant limits the pre-presentation queue to three pictures, the timed handoff to one, startup audio to one frame period and the high-water target to 1.5 periods. A cold 720p24 Part 2 run produced 480 decoded and 480 drawn pictures with 816 KiB sampled low, then a 720p30 Baseline attempt failed with 192 KiB. The queue constraint alone did not resolve playback after seeking. Output counters are not external scanout verification or a test of audio continuity.

## Stop and Home memory overlap

The Stop request through RPC can ask the GUI to reload the previous window while the decoder owns video references. The Xbox application's own StopPlaying already closes the player first and restores the previous window afterward. The following dispatch markers come from reduced-GL, bounded-queue builds. Both used the same media order, including a failed High-profile attempt at the start of each boot. The diagnostic change left the early return to Home to StopPlaying for active fullscreen playback.

| Trial | Available on entry | After early PreviousWindow | After StopPlaying | MP4 worker |
|---|---:|---:|---:|---|
| before64, Part 2 | 2,228 KiB | 24 KiB | 9,936 KiB | Clean |
| before64, Baseline | 2,712 KiB | 92 KiB | Already inactive | Error inside PreviousWindow |
| after64, Part 2 | 1,716 KiB | Deferred | 8,848 KiB | Clean |
| after64, Baseline | 2,344 KiB | Deferred | 9,744 KiB | Clean |

For the failing Baseline case, see before64 events 236–241 in [the lifecycle records](lifecycle.csv). PreviousWindow entered at 45,001 ms, the decoder errored at 45,059 ms, the worker returned (0,0) at 45,085 ms and PreviousWindow returned at 45,248 ms. RPC alone reported success. In repeat64 the two Part 2 Stop checks both passed. The Baseline decoder failed earlier, during seek, with only 188 KiB sampled low. The ordering change cannot solve allocations that fail before Stop. This is a low-memory guest finding, with no causal claim about physical console disconnects or a 128 MiB Stop freeze.

## Exact patch pair

The [two test patches](kit/README.md) narrow the SD change to a known 64 MiB or smaller title budget at 480 or 576 lines. They restrict the delayed window change to a playing fullscreen video on the XODK app. The exact-pair build keeps normal playback queues. Both guests read back the same XBE beginning 501a7f4d. Full identifiers are in [the guest manifest](guests.csv).

* **exact128** passed all seven video control checks. They cover High-profile H.264 Stop, completion, short replay and Stop while paused, plus Part 2, MPEG-2 and Baseline H.264 Stop controls. Home navigation responded after the sequence. None of the tested video cases left fullscreen active.
* **exact64** had 12,900 KiB available on the Home sample. High-profile H.264, the first Part 2 trial and Baseline H.264 failed at 720p. Repeating Part 2 succeeded with 1,024 KiB sampled low. The 480p24 Stop and natural completion passed with at least 3,768 KiB at host samples. This does not establish robust support for stock RAM.
* [Non-video checks](nonvideo.csv) passed on both. An idle video Stop and a video Stop while audio was active returned RPC error -32602. In the second case the audio player remained active and its clock advanced. Stopping the correct audio player returned to Home with no active player. Invalid calls can be rejected before reaching the application message handler.

Keep the SD graphics change and the guarded Stop dispatch as separate candidates. Do not enable the tight queue globally on this evidence. The tests did not exercise PAL, games, slideshows, non-Home launch contexts or an EOF race. Physical validation remains necessary.

## Where the image memory goes

The [XODK converter experiment](SDK.md) recovered exactly 364 image pages in both the 64 and 128 MiB guests. It saved 1,456 KiB by shortening the preload ranges of compacted metadata. That gain was measured before GUI startup. It can be tested independently of menu or decoder changes.

The original diagnostic occupies 6,637 image pages, including 17,260,544 bytes of code, 3,223,552 bytes of read-only data and 2,826,240 bytes of writable data after section alignment. Only 19,380 bytes of writable data are present on disk. The rest includes working storage that has to exist at runtime. The [symbol inventory](tables.csv) uses the exact linked diagnostic and sizes from its FFmpeg 9.1 sources. It accounts for 2,043,572 bytes of selected arrays, excluding linker padding. Each range lies in the XBE's zero-filled writable area. [The checker](kit/inspect_tables.py) requires the pinned unstripped PE.

| Linked arrays | Declared bytes | Source in FFmpeg 9.1 |
|---|---:|---|
| Power-of-two transform tables for float, double and int32 | 1,048,784 | libavutil/tx_template.c, tx_priv.h |
| XYZ gamma conversion, four arrays | 278,528 | libswscale/utils.c |
| MPEG audio 4/3 exponent and value | 164,140 | libavcodec/mpegaudiodata.h |
| MPEG-4 run-level table, selected inter table | 137,216 | libavcodec/mpeg4videodec.c, rl.h |
| Microsoft MPEG-4, selected VLC buffers | 302,304 | libavcodec/msmpeg4dec.c, rl.h |
| IntraX8 VLC | 112,600 | libavcodec/intrax8.c |

FFmpeg's libswscale already offers on-demand XYZ storage with CONFIG_SMALL in this source revision. The linked library has CONFIG_SMALL off. A focused change should preserve allocation failure handling and matching cleanup. The TX tables include 15 powers of two from 8 through 131,072 in each precision. They are initialized on use but reserve image space at startup. Any conversion to lazy allocation would need to preserve alignment, thread-safe first use, supported transform sizes and assembly references. A stripped feature set would need a full codec and audio compatibility review. None of these table sizes are verified savings.

The menu already constrains static skin images to 96 pixels on a 64 MiB title and accelerates unused texture eviction under 6 MiB. The app's artwork release and early fullscreen transition use a 12 MiB free-memory threshold. The diagnostic MP4 queue contracts under 8 MiB free on budgets below 96 MiB. Otherwise its default pre-presentation limit is 12 plus a distinct timed handoff. At 1280×720 the budget formula estimates 1,548,288 bytes per aligned picture. An increase in free RAM can cross thresholds and leave a larger working set active. These static limits warrant testing independently of available RAM and largest allocatable blocks. Kernel cache pages count system cache, excluding Kodi's application-managed textures.

## Checking actual texture accounting

The [artwork readings](artwork.csv) cover two 64 MiB builds with the guarded SD and Stop patches, shortened preload ranges and tight queues. The variants differed in when the app attempted to release unused artwork and leave Home. The first used the existing 12 MiB threshold. The second also requested cleanup and fullscreen entry before OpenFile on the limited budget even when more than 12 MiB was available. All readings are synchronous application-thread snapshots. The active texture count is CGUITextureManager's size estimate. It excludes unused, hardware-side, decoder and large-image allocations.

* For the first open, the texture manager reported 1,564,816 bytes on Home and 458,032 bytes in fullscreen. On subsequent opens it reported 1,525,312 and 418,528 bytes. Each transition removed 1,106,784 bytes from the active map in both builds.
* Forcing the transition earlier moved that decrease ahead of OpenFile. It did not increase available kernel pages immediately. The three before and after cleanup samples in artLow64 were 13,524 → 13,524, 13,000 → 13,000 and 11,456 → 11,456 KiB. Freed allocator blocks can remain inside a heap. After OpenFile, worker allocations overlap measurements and obscure their individual contributions.
* Both builds passed the 720p24 Part 2 and 720p30 Baseline Stop controls. Each then decoded and drew all 600 Baseline pictures in the 20-second EOF test with no reported late or overflow discards. The worker sampled 488 KiB free at its lowest point in art64 and 644 KiB in artLow64. In art64 the first sample after playback showed Home and idle. The subsequent settled RPC check timed out. FTP still returned the logs, all recorded close edges paired and the empty-queue EOF callback was present. The overall control is marked as failed. In artLow64 the final RPC check and Home navigation passed.

These data do not establish a benefit from forcing earlier artwork cleanup or explain the timeout. Keep the existing artwork policy. Additional Home launches and different library views would be required to test aggregate memory pressure. The [art64](art-sections.csv) and [artLow64](artLow-sections.csv) section layouts use the same preload policy.
