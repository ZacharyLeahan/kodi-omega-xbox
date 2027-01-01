# Xbox playback engineering journal

The starting point is Omega commit `80e2d0d745` on `experiment/youtube-resolution`. That XBE exposed resolution and decoder controls for xemu. This journal follows the physical Xbox work of December 31, 2026. Entries reconstruct the order of discoveries from the recorded work, and the checkpoints preserve related changes together. Git dates reflect the actual checkpoint times. The historical XBEs were built with local changes, so use their recorded hashes and matching symbols when comparing runs.

The test machine is an original Xbox with 128 MiB and a stock 733 MHz CPU. XODK v0.1.16-BETA is the main toolchain. Use OXOS for attribution and the regular kernel for acceptance. Direct S3 input and Cam Link capture use the Windows companion. Keep title files and a separate writable profile under a temporary E drive directory. Never replace the dashboard. Compare the same packets or the same identified pictures. Separate media time, unique presentations, display refresh and decoder throughput.

Entries marked **default path** affect the ordinary build in this branch and require release review. **Experiment** means opt-in code, a probe, or a recipe for a disposable build. **Evidence** records observations only. No entry implies a public release. The full-speed criterion is sustained native source cadence with no skipped pictures or audio starvation. Fast trades deblocking quality for throughput. Adaptive and skip_nonref explicitly discard work and cannot qualify.

## 01  Measure native playback on a real Xbox

**Experiment.** The xemu selectors needed a hardware path with real entropy. The physical and emulator entropy flags are mutually exclusive. The extra controls and processor counters require a trace build. Keep the ordinary Watch selection unchanged. [Initial hardware data](tools/youtube-resolution-hardware.csv) distinguish source from display resolution. On the regular kernel, 720p25 Normal reached 8.5 fps at either display size. At 720p output, 480p25 Fast reached 21.5 fps with 125 starvation transitions. Changing output size did little for the decoder.

Adaptive was a subsequent diagnostic. It changes the audio reserve and permits non-reference picture discard under pressure. [Early 720p comparisons](tools/youtube-720p-deep.csv) explain why a clock approaching 1.0x cannot establish full speed. Leave this mode out of no-skip measurement.

## 02  Move prediction onto the Pentium III

**Default path.** The first 4,441 OXOS samples showed horizontal, vertical and diagonal luma filters responsible for 32% of self time, plus 9.8% in chroma. Explicit MMX avoids LLVM's SSE2 requirement for some intrinsics. Reusing one chroma row saves repeated input work. The [scalar comparison](xodk/player/test-h264-mmx.c) covers 12,369,920 pixels. Rebuild FFmpeg with [the patch list](xodk/player/build-ffmpeg.sh). The patch retains the FFmpeg license.

[480p measurements](tools/youtube-480p-mmx.csv) show 19.18 to 24.73 to 24.81 fps through row reuse on OXOS. Regular kernel Fast presented 1,615 pictures over 64.670 seconds at 81.5% busy, with one late picture and zero starvation transitions. Normal reached 23.35 fps with 220 transitions. These numbers establish the quality tradeoff on this source. Later SSE1 copy and chroma work took the 720p25 Fast OXOS test from 14.46 to 15.08 fps.

## 03  Isolate receive starvation from H.264 decoding

**Default path.** The [standalone XODK reproduction](xodk/tests/network/README.md) separated network pressure from video work. In the isolated test the idle run completed 48 range pairs in 13.226 seconds without receive exhaustion. Under CPU load the recovery run completed 16 pairs in 72.507 seconds with 364 exhaustion events.

The [matched console trials](tools/youtube-network-hardware.csv) went from 178 exhaustion events with 64 buffers to 36 with 128. Serializing each 192 KiB transfer within one playback and prioritizing the short-lived I/O workers brought the count to zero with 64 buffers and eight still free at the low point. Keep separate audio and video queues. The SDK driver stays unmodified. The packaged-driver confirmation reached 24.97 fps at 480p25. Adaptive 720p reached 15.24 fps despite a 0.9997x clock. Network relief and video throughput are different outcomes.

## 04  Test the first NV2A routes and preserve the network controls

**Experiment.** A retry for three transport failures is confined to trace builds. Full TLS and range validation still applies. The [test ledger](YOUTUBE-RESOLUTION-TRIALS.md) includes build hashes, methods, recovery and the earlier natively fetched streams.

**Evidence.** [NV2A results](tools/youtube-nv2a-hardware.csv) show 16.99 fps for ordinary uploads versus 15.62 with a full GPU wait. Padded rows, fences and decoder changes recovered 17.38 in a combined build. The [chroma probe](xodk/tests/h264/README.md) compared all fractional phases against FFmpeg. The 7,200-prediction checkerboard had 55,480 wrong samples. GL submission and completion cost about 50 ms, readback 520 ms, and the hot MMX comparison about 2.55 ms. Different destination footprints limit the comparison. Reject that specific fractional-filter and readback route. Keep testing display access to already completed reference pictures.

## 05  Remove an MPEG-2 frame copy

**Default path.** For aligned widths and five available picture slots, the XODK MPEG-2 row provider uses the vendored decoder and CFile adapter to write into the queue. Protect the shown and ready slots. Follow the returned presentation identifier through B-picture reorder and final reference drain. Retain the four-picture copy path when a fifth slot is unavailable.

The combined 20-second 720p24 test improved from 425 to all 480 pictures with no audio gaps. CPU fell from 96.88% to 91.48% while low available memory fell from 48.54 to 43.70 MiB. Other changes were present. This is a combined measurement. Production still has late-upload and coalescing behavior. The separate timed presenter is evaluated below.

## 06  Recover historical x86 paths in isolated builds

**Experiment.** New FFmpeg releases no longer dispatch all the original MMXEXT paths on Pentium III. The [historical trial](xodk/player/pentium3-trial/README.md) selects 8-bit kernels from FFmpeg n4.4 commit dc91b913 and adapts them to the n9.1 context. Keep LGPL notices, the ISC macro notice and the MIT license for the borrowed XODK code. Check input hashes and put and average semantics, negative pitches, bounds and x87 state before timing. Weighted prediction, deblocking, IDCT, entropy, cache layout, surface allocation and the subsequent ring remain separate build inputs.

The early cumulative 720p25 experiments advanced from 17.02 to 18.80, 20.17 and 21.05 presentations/s. The 480p30 sequence ran at 26.30, 28.83, 29.68 and 29.98. The cumulative comparison includes scheduling changes. It cannot establish any single kernel's contribution. Keep application changes and SDK claims separate. See the next checkpoint for controls, the slow trials and longer runs.

## 07  Measure cadence through audio, presentation and the capture device

**Experiment and evidence.** [Benchmark instructions](xodk/tests/playback/README.md) pair clean and counter builds. [The acceptance report](VIDEO-CEILING.md) covers RAM, CPU, clock, seeking, network delivery, capture and unsuccessful experiments. A small LAN buffer delivered 1,421 of 1,440 MPEG-2 pictures at 24 fps with an audio gap. The timed queue delivered all 1,440 without gaps. Clean marker recordings confirmed all pictures at 24 fps with two B pictures and at 25 fps without B pictures on disk and LAN. The 30 fps two-B test failed at 436 of 600.

A larger audio reserve at 480p30 Fast reached 3,719 handoffs over 124.104 seconds without starvation, with 17.52 MiB free at the low point. This leaves little headroom. The faster 720p openings still accumulated deficits. The SDK controls, capture calibration and opt-in player changes belong in the same evidence chain. Neither the timed queue nor that reserve is enabled by this checkpoint.

## 08  Check the movie guide against real scenes

**Evidence.** [Six film encodes](xodk/tests/playback/film/README.md) used identical local and HTTP bytes. Parasite and Babygirl are cropped 1280-wide, 23.976 fps, 2,158 pictures per 90 seconds. H.264 Baseline CRF21 reached 23.888/23.824 fps on the first scene with 46/95 audio starvation transitions and 20.343/19.592 on the second with 1,150/1,199. Part 2 Q5 delivered every picture for both films on both transports without queue starvation. Higher quality tests supported Q2 for the first film and Q3 locally for the second. The latter needed Q4 over LAN. The [encoding guide](BLURAY-ENCODING.md) covers feature-length margin, color metadata and the distinction between source VMAF and HDMI evidence.

In the [YouTube sweep](xodk/tests/playback/film/STREAMS.md), the first 600 estimated handoffs on 720p25 rose from 21.10 to 22.89 fps with the CPU layout and 23.88 with direct surfaces. The latter ended at 22.63 with 194 audio gaps. A combined offset and direct attempt froze. Revisit ownership and fences before reusing those surfaces.

## 09  Fence decoded surfaces and account for profiler cost

**Experiment and evidence.** [The PIII study](xodk/tests/playback/p3/README.md) links historical mailing lists and FFmpeg sources to the kernels, startup conditions, symbols and disassembly. A bank of cached contiguous reference surfaces and three independently fenced texture sets avoid the presentation copy. The CPU still reconstructs H.264. Wait for the GPU before releasing its references and retain the copy fallback. First-600 median draw cost fell from 6.02 to 0.32 ms, with the 25 fps stream rising from 22.13 to 24.99 fps. The longer Fast runs reached 23.73/21.56 fps and recorded 289/308 starvation transitions. Success on the opening did not carry into motion.

[The profiler investigation](xodk/tests/playback/p3/XODK-PROFILER.md) isolated a 24.72 ms periodic heap scan. Sampling lowered one 22.45 fps window to 19.80. Preserve paired unprofiled runs and separate profiler overhead from the [existing SDK candidates](XODK-UPSTREAM-CANDIDATES.md). Full filtering and Fast remain separate measurements.

## 10  Count instructions, then measure whole blocks

**Experiment.** The [assembly study](xodk/tests/playback/p3/assembly/README.md) maps sampled instructions back to the archived executable. Packed CABAC stores added reloads, and faster individual copies did not consistently improve decode. Discard the broad combination, down 1.37%. At a 1344-byte pitch, specializing prefetch added 0.57% throughput and one SSE1 call for all three planes added 1.53% at 25 fps and 1.67% at 24 fps. The 24 fps control's slowest 100 packets reached just 17.78 fps. The 464-packet backlog requires over 128 MiB of decoded pictures to cover by prebuffering alone.

On the hard 25 fps interval, matched regular-kernel recordings identified 569 pictures at 21.34 and 21.71 fps. Cam Link reported input drops during the second recording. Both runs froze around manual Stop and required separate power cycles. Retest at the 1408-byte playback pitch and distinguish natural drain from manual Stop. The [source recipes](xodk/tests/playback/p3/assembly/source/README.md) preserve alternatives without changing release defaults.

## 11  Reuse unrounded interpolation inside each prediction

**Experiment.** In the [1408-byte confirmation](xodk/tests/playback/p3/assembly/README.md#same-pitch-confirmation-on-the-xbox), 115 frames on each native stream matched across nine decoder modes. A local xemu run independently matched the nine signatures. The physical control and candidate replayed identical packet bytes with profiling off. Three-plane copying lost 1.23% and 2.16% on those runs. Literal prefetch offsets were within a percent. The whole-block cache served just two of 208,429 lookups. Reject those options for general use.

The [MMX intermediate cache](xodk/tests/playback/p3/assembly/source/strip.md) reuses signed horizontal samples before clipping, where reuse is guaranteed. Both implementations passed 204,800 checks each. The 16-wide phase 6 put improved from 3,112 to 1,801 cycles hot, but only 4,839 to 4,799 dispersed. Full-prefix throughput changed by +1.165% at 25 fps and -0.060% at 24 fps. The rotating-register version fared worse. Timed packet subsets cannot establish sustained playback.

## 12  Keep trace configuration consistent

**Experiment maintenance.** Both application users of YouTubeProbe.h must see the same definition of the inline range helper. The trace CMake source list originally applied the retry flag to only the streaming consumer. Compile the feed reader with the same definition when the trace options are enabled. The feed reader emitted identical code across 274 executable sections, 121,836 bytes in each build. Switching the helper to static inline instead changed the streaming object's normal code layout, so that approach was discarded. No timing comparison uses this build-only fix.

Reapplied the packaged H.264 patch to the matching clean FFmpeg templates and checked reverse application. GCC on the x86 host passed 12,369,920 reference pixels and guards. A clarification for the MM_SECOND comment in the original patch is that a saturated signed intermediate can also clip to black. Keep the original patch text for reverse detection on existing trees. The independent mixed-phase tests include both extremes.

## 13  Challenge the apparent gain on longer scenes

**Evidence.** The [longer replay](xodk/tests/playback/p3/assembly/README.md#longer-decoder-replay) tested the unrounded horizontal intermediate against the original fusion path. The short 25 fps gain disappeared, with 42.055 versus 42.048 seconds of decoder wall time. At 24 fps that fell from 45.075 to 44.565 seconds. The slowest 100 were 18.11 fps after the change. The worst 464-packet interval still needed 19.07% faster decoding before other work. There is one pair per title. Do not promote this kernel based on that evidence.

The [offline check](xodk/tests/playback/p3/assembly/verify_archive.py) validates the archived tables without a console or the original media. Packet sizes and PTS are identity checks within this capture set. Their hash is not a digest of the compressed video payload.

## 14  Compare identical HDMI scenes and isolate a shutdown failure

**Evidence and unresolved failure.** The [static release trial](xodk/tests/playback/p3/assembly/README.md#static-release-with-the-horizontal-intermediate) ran at native 1280x720 with Fast, the regular kernel, no profiler and no continuous polling. The 25 fps source reached 25.005 fps on the easy interval and 21.973 fps on the difficult interval. All 569 pictures in the latter matched the reference. The initial control reached 21.340 there, but the cutoff and run conditions differed. One capture per build cannot isolate the cause. The fixed-input control and a 24 fps release repeat were cancelled after the third freeze. The remaining 24 fps evidence comes from prior live playback and the current isolated replays.

The player froze after the last identified picture without a manual Stop. The silent recording held that image for 421 samples. USB completion counts for all four receivers stopped and FTP and RPC became unavailable. After manual recovery the last persisted log entry was the fullscreen opening. The next diagnostic should persist exit markers around worker join, bookmark handling, audio shutdown, GPU retirement and stream destruction, starting with local media. No cause is assigned yet.

After recovery, verified the installed dashboard hash and fresh HDMI output, checked all test binaries and media, then removed only the isolated experiment folder. The ordinary dashboard and original movie files were preserved. Replaying the three recordings regenerated the camera summary byte for byte. The archive verifier checked 20 groups, 125 passes, six matched camera windows and three host sources. All 19 local XBE and executable pairs matched their manifest. These identities include builds that were never run.

To follow this series, run `git log --reverse --oneline -- xbox/PLAYBACK-JOURNAL.md` in the Omega checkout. Each milestone is a local checkpoint. The default-path changes in 02, 03 and 05 require review independently of the experimental features. Keep the standard source selection and filtering unchanged until the decoder, sustained presentation, audio and shutdown criteria pass together.

## 15  Reject mixed HTTP reader layouts before deployment

**Build defect and fail-first test.** The previous scratch linker compiled
`XboxHttpFile.cpp` with the read-ahead header and reused an older
`FileFactory.cpp.obj`. In probeEndStrip the HTTP branch at 0x24fcca
allocates 96 bytes. It initializes offset 4 with -1 at 0x24fcf2. In the
104-byte reader this field owns a worker. The destructor reads offset 4 at
0x75590a and can call the worker destructor at 0x75591a with an invalid
pointer. Closing an HTTP object even after a failed probe is unsafe.
A bookmark update can reach this path through file date lookup.

The [offline checker](xodk/tests/playback/lifecycle/HTTP-ABI.md) compared
the executable code with the XBE. All three images from 14 failed. Plain
uBase and yt-base passed at 96 bytes. uSmooth, uRelease and
cBankRingFusionClean passed at 104. A deliberate PE/XBE mismatch failed.
The new lifeCopy diagnostic passed both an independent XODK sizeof probe
and the linked-image test at 104 bytes, including the constructor call.
The factory, CurlFile and reader were compiled together next to the same
staged header. No stale binary was rerun. This is a local incremental-link
error. A hardware trace is still needed to tie it to YouTube shutdown.

## 16  Trace shutdown from decoder entry through the final file close

**Physical recovery.** With the corrected link, the [ten regular-kernel
runs](xodk/tests/playback/lifecycle/README.md) closed successfully. The
local and LAN controls covered Part 2 and High H.264. A second launch,
paused Stop, seeks, local and LAN EOF and actual native YouTube EOF all
completed. In all four YouTube closes the bookmark call created and
destroyed the corrected HTTP object before audio and GL cleanup. In the
three direct-surface tests every borrowed reference was released after
the fence. Physical CloseFile durations were 37 to 156 ms including trace
writes. The 128 MiB xemu diagnostic completed seven local launches.

The trace supports the stale factory as the strongest explanation for
checkpoint 14. The original frozen CPU state is unavailable. Keep those
three images quarantined. The [new diagnostic](xodk/tests/playback/lifecycle/physical.csv)
adds a synchronous wait and cannot establish clean performance. A 74 s
direct run reached only 68.491 s on the media clock. The 720p seek on
copied surfaces took 3,985 ms to first picture even though it landed
within 26 ms. Both require more work.

## 17  Reproduce a separate mutex race under controlled preemption

**Upstream candidate.** The waiting thread's queue lock cannot exclude
a new caller that acquires the mutex on the fast path. In the deterministic
[host regression](xodk/tests/playback/mutex/README.md), both a competing
lock and a competing try_lock could create two owners. A second atomic
compare-and-exchange under the queue lock limited both cases to one,
preserved the queued handoff and rejected try_lock after the retry won.

Reviewed the [XODK tracker](XODK-UPSTREAM-CANDIDATES.md#mutex-ownership-across-preemption),
the pinned implementation and public development source, issues and PRs
through #18. No match found. This belongs to the XODK runtime. No NXDK
equivalent was demonstrated. Hardware incidence remains unknown. The
application, installed SDK and running console retain the original runtime.

## 18  Follow individual video pictures to the display controller

**Calibration.** A [bounded display observer](xodk/tests/playback/meter/README.md)
links each source picture to the buffer selected at vertical blank. The
physical 720p30 control delivered all 600 IDs, and the Cam Link audit
matched all 599 intervals exactly. Elapsed time was 20.005 s with 74.32%
CPU. At 24 fps the observer saw all 480 timestamps in 20.004 s at 59.63%
CPU. Neither showed a queue-empty transition. Both still held at least
one picture for five blanks (83.33 ms), a reason to revisit scheduling.

The audio adapters distinguish an application queue, mixer silence
insertion and a device ring underrun. Compiling unmodified XODK and
SDL inputs matched the SDK archive before adding the probes. Their
hardware validation and the separate cost of instrumentation remain
open. No software clock estimate is a measurement of acoustic sync.

## 19  Trace stalls to indexed MP4 buffering on both transports

**Experiment.** The first full Big Buck Bunny Q3 disk run showed all
19,037 frames but took 659.918 seconds for a 634.567 second movie.
All 63 long holds with idle CPU aligned within four frames of separate
9,436,762-byte [AVIO refills](xodk/tests/playback/avio/README.md). LAN
and local seeks reproduced the same ten refill stalls. The smaller AVIO
policy preserved every packet on the host across nine complete movies
and nine seek replays. Credit FFmpeg's MOV index work and see the
interleaving discussion linked from the replay.

The [128 MiB Xbox trial](xodk/tests/playback/readahead/README.md)
compared 1,697 visible timestamps per tail on the regular kernel.
A 64 KiB cap cut maximum read latency from 615 to 21 ms locally and
1,043 to 30 ms via LAN. A local 4 MiB worker with the smaller AVIO
buffer raised delivery from 28.157 to 29.225 fps and reduced mixer
silence from 3.712 to 1.493 s. No skip can explain the gain. Do not
claim full speed. The worker passed 56,000 randomized host iterations,
in-flight seek, truncation and error recovery.

The hardest 570 pictures reached 27.824 fps on the ordinary kernel,
26.021 with the OXOS runtime and 24.282 with sampling. The largest
self cost in 6,011 CPU samples was mpeg4_decode_block at 26.5 percent,
followed by MMX IDCT at 12.2 percent. Two scalar motion copy routines
together took 4.9 percent. These are the next targets.

## 20  Separate the 64 MiB application budget from loader padding

**Emulator evidence.** [The stock-RAM matrix](xodk/tests/playback/limited/README.md)
contains 23 guest boots, 96 trials and 8,172 lifecycle markers. The
evidence checker counted 61 passes, six RPC-only and 29 failures. Even
a successful RPC response can conceal a decoder allocation failure.
A bounded queue could complete 600 Baseline pictures, but one final
menu check timed out and the guest used SD output. Active texture
accounting fell by 1,106,784 bytes on eviction with no immediate kernel
free-page gain. Keep the stock-memory settings experimental.

**XODK candidate 8.** The [packaging study](xodk/tests/playback/limited/SDK.md)
measured 364 excess committed pages (1,456 KiB) in two preload ranges
across matched images. Keeping addresses and live unwind data intact
preserved exception propagation through cleanup and rethrow in an
independent pair. Check other section layouts and physical loader
accounting before proposing a general change. The source, public
issues and PRs through #18 yielded no equivalent. The current evidence
does not implicate NXDK. No installed SDK or console was changed.

## 21  Hold all Q3 tail timestamps with aligned reads and two-row motion

**128 MiB hardware experiment.** In the [motion study](xodk/tests/playback/motion/README.md),
FFmpeg's 16-byte copy made two 8-byte passes. The first vertical rewrite
spilled to a 96-byte i386 frame. Replace that formulation with alternating
register pairs, then bring disk and destination offsets to a common 4 KiB
boundary after seeks. Host comparisons passed 645,120 pixels against
FFmpeg plus 2,820,096 scalar cases and all unsigned byte pairs. The
aligned producer passed the random cursor test and alignment assertions.

In the same 570-picture interval of Big Buck Bunny Q3, the 10-bit VLC
trial raised 27.824 to 29.105 fps. Both motion changes reached 29.507,
then aligned disk reads reached 29.974. The last trial had no missing
mixer samples or queue underruns. All 1,697 tail timestamps reached the
display. Only 654 of 1,696 gaps were two refresh periods. The 99.27
percent CPU peak and uneven pacing warrant a separate scheduling test.
Do not generalize a tail measurement to an entire film or to LAN.

## 22  Decode signed Part 2 coefficients without changing the pictures

**Decoder experiment.** The two busiest sampled instruction pointers
followed source and VLC loads. Nearly half the inter blocks were
empty. [The optional FFmpeg transform](xodk/tests/playback/vlc/README.md)
skips empty residual work and combines sign, run, length and dequantized
level in a 128 KiB lookup. Unsupported cases fall back to the original
decoder. Preserve FFmpeg n9.1 attribution and LGPL source requirements.

Before motion and disk alignment, the hot window reached 27.824 fps
stock, 29.105 with the small C table and 28.617 with a longer table.
Handwritten i686 code reached 28.859. Two variants reached 29.155,
a margin too small to prefer their complexity. Keep the small table
as the comparison candidate. The variants matched the reference in
targeted host windows and the i686 bit-reader trials passed 2,621,440
cases each. Complete movie checks and application acceptance remain
separate.

## 23  Pace every picture against its display refresh

**Presentation experiment.** The [hardware comparison](xodk/tests/playback/pacing/physical.md)
counted source-to-scanout spacing. Absolute targets improved the local
Q3 tail from 654 to 1,335 correctly timed intervals out of 1,696. Lowering
only the per-movie decoder priority produced 1,696 out of 1,696 and zero
missing mixer samples. The two controls delivered 599 out of 599 exact
two-blank intervals and 479 out of 479 exact alternating intervals.
The scheduler tests cover wrap, stalls, drift, 24, 25, 30 and 50 Hz cases.

The LAN peak still reached only 25.59 fps with the CPU fully occupied.
Preserve the [qualification protocol](xodk/tests/playback/movies/criteria.md)
for the upcoming end-to-end tests. These are release-optimized lab
images with measurement probes. No shipping defaults have changed.

## 24  Match all nine movie decodes to the original FFmpeg path

**Correctness.** The [10-bit C decoder](xodk/tests/playback/vlc/README.md)
matched all 173,895 YUV pictures across the nine supplied movies, with
the same frame checksums, types and PTS. The second pass rechecked all
input hashes and reproduced the complete output table. Both host paths
used the same generic IDCT. This isolates coefficient decoding from
MMX, scanout, networking and audio.

The [scene census](xodk/tests/playback/vlc/scenes.csv) explains why
scrolling credits can cost more than action shots. Bunny Q3 at 543-562 s
exceeded the 586-605 s window in average coefficient count. The later
one contains the highest individual bitrate second. Include both,
Sintel's dragon close-up and Tears of Steel's robot sequence. Lower
bitrates can reduce entropy work while leaving similar residual work.

## 25  Keep capture discontinuities out of A/V measurements

**Measurement correction.** The default DirectShow capture included a
230 ms timestamp discontinuity near startup. Treating PCM as continuous
suggested a 172 ms video lag. [Block timestamps](xodk/tests/playback/meter/hdmi-observations.md)
resolved the discrepancy with the 20 ms buffer run. Both showed an
apparent 56 ms lead, including any capture bias. The prior film segment
had 406 ms of audio progress variation and the new one had 2.1 ms.
No player clock change follows from a capture offset alone.

The audio host test covers contiguous data and three gaps. The
[full-film scorer](xodk/tests/playback/movies/grade.py) and independent
synthetic regression distinguish late presentation, missing scanout,
repeated timestamps, stale dumps, device underflows and mixer silence.
The display watch and original movie credits stay separate from private
recordings and any distribution decision.

## 26  Rebuild a probe-free candidate from a committed tree

**Experimental integration.** The [isolated recipe](xodk/tests/playback/release/README.md) stages one Git revision with separate dependencies and output. The clean 946-step build from 9dd70f663995 produced XBE c69260c179be88339905ef7dd825fcc3b955673298657b0ce97d9d767e2d1b04. It includes the fenced bank, bound on AVIO growth, page-aligned local reader, short signed Part 2 table, paired motion routines, absolute presentation and movie priority. No trace selector, temporary clock hook, console hash command or sampling code is required.

The linked check matched 355,473 bytes and 161 symbols from 14 selected inputs. It masked 11,776 relocation bytes. An incorrect coefficient object failed. The HTTP factory and consumer agree on 104 bytes. In the matched prototype pair [images.csv](xodk/tests/playback/release/images.csv), the observer image preloads 1,360 KiB more than ordinary while the file grows just 4 KiB. This is a memory cost, independent of runtime overhead. The release image has passed the build checks only. Keep its physical evidence separate from the ongoing movie measurements on f9ca3be1.

## 27  Index the evidence by technique and check the historical control

The [technical ledger](VIDEO-OPTIMIZATION-LEDGER.md) maps techniques to controls and separates decoder-only throughput, console scanout and emulator evidence. Han Chen's chapter 3 tables 3.1 and 3.4 through 3.7 confirm the 14.06, 32.02, 35.13, 39.96 and 62.09 fps sequence on a 933 MHz PC. It used a 772-picture MPEG-2 aquarium clip with hardware overlay colour conversion. Moving actual motion-vector hints ahead of residual parsing is a different hypothesis from the literal prefetch offsets rejected in 11. Its transfer to Xbox still needs measurement. The historical AGP output gain overlaps work already removed by the three-set binder.

## 28  Qualify the full Big Buck Bunny Q3 timeline on disk and expose LAN silence

**128 MiB physical Xbox, regular kernel, measured Release.** [Movie evidence](xodk/tests/playback/movies/README.md) confirms every 30 fps picture in natural order, 19,037 on each route. File and XBE fingerprints agree. Local playback lasted 634.568 s with exactly two refreshes per picture interval, zero missing mixer frames and zero APU events. CPU averaged 72.96%, peaking at saturation during the credits. The estimated first scan took 677 ms. This replaces 659.918 s and 68 large stalls on the earlier copied-surface control. Multiple changes are present.

The LAN path took 641.903 s and missed 352,256 stereo sample frames. Device underruns remained zero. Its worst one-second interval needed 1.30 s. Reject Q3 LAN on this input. [Offline replay](xodk/tests/playback/movies/audit.py) checked the per-gap exceptions, percentiles and total time against both summaries. Independent test cases rejected damaged traces. Absolute HDMI offset remains uncalibrated.

## 29  Reject sparse IDCT rewrites after repeating the i686 comparison

**Host experiment, no deployment.** The [inverse-transform study](xodk/tests/playback/idct/README.md) reproduced 18,938,548 calls over six sampled windows, then linked each alternative directly against the renamed Xbox COFF reference. Both runs agreed on the coefficient census. Six alternatives and a reassembled baseline passed 262,144 synthetic and 149,128 sampled movie cases each. A 14% speedup on one put path covers too little work. Combined changes lost ground on at least one difficult scene or repeat. No CPU gain is claimed for the console.

## 30  Separate a diagnostic pass from clean playback acceptance

The [acceptance document](NON-FUNCTIONAL-REQUIREMENTS.md) formalizes the distinction in issue 114. A diagnostic pass for LB3 remains unverified for ordinary Release. NB3 fails from observed mixer loss and timing alone. The host comparator requires an independently observed matched workload and rejects reused evidence. Pass, fail, absent, wrong-route, duplicate and invalid cases passed the regression. The offline movie check still reproduced all 38,072 intervals.

## 31  Audit dispatch from XBE code back to FFmpeg parent revisions

[Target dispatch](xodk/tests/playback/dispatch/README.md) matched by name across f9ca3be1 and c69260c1. Thirteen of 369 rows are empty under the chosen configuration. The [independent evidence check](xodk/tests/playback/dispatch/check.py) passed 1,984 emulated pixel probes, 11,656 host pictures, 539,493 physical fractional requests and 12,899 historical OXOS worker samples. The three sources do not measure the same workload. Four C-named weighting entries reach MMXEXT. Most intra predictors are scalar, but named intra cost was small in these Fast traces. See the [source review](VIDEO-OPTIMIZATION-LEDGER.md#what-the-linked-decoder-actually-selects) before revisiting old optimizations.

## 32  Validate two H.264 prediction shortcuts before measuring them

**Experimental.** [Implicit weighting](xodk/tests/playback/pair/README.md) reads one whole-sample predictor from the reference. [Spatial B prediction](xodk/tests/playback/spatial/README.md) shortens the direct predictor in selected skipped blocks. Both preserve decoded pictures. The host matrix, i686 helpers and archived score controls passed. Verification includes difficult boundaries, not just elapsed time. XBE 96b662a78fbb0cef38ecaadf4bc49197b235fe8809041e30d1a88b2d12da946f is a four-arm decoder-only probe with 1,344-byte pitch. Do not combine its absolute rates with the 1,408-byte playback-pitch trials.

## 33  Move reference hints between motion derivation and residual parsing

**Diagnostic preparation.** [Early-address study](xodk/tests/playback/early/README.md) and [model limitations](VIDEO-OPTIMIZATION-LEDGER.md#motion-vector-triggered-h264-prefetch). The initial address helper used the wrong final chroma line for an odd x case. Reject the first title. The correction preserves decoding and passes all i686 boundary cases and host pixel comparisons. The staged six-way title a6710e79951b451e8b131e64e67bf6c63cd373bdc170db8c866e951fbced206c matched its unstripped .text and coherent 104-byte HTTP reader. Host archive and parser checks passed. Measure compressed prefixes on real hardware before promoting a schedule.

## 34  Switch quantizers at verified scene boundaries without encoding again

**Offline encoding experiment.** The [adaptive clip](xodk/tests/playback/zones/README.md) retains Q3 on 16,367 of 19,037 pictures. A first remux changed the last audio packet duration, so it was excluded. The corrected file matches all expected decoded frame digests and all 29,747 AAC packets including trim. The measured quality sample fell by 0.056 VMAF. Credits scored 100 at all three settings despite a 4.14 dB luma PSNR spread. The experimental file is independent of the nine originals and requires a separate physical run.

## 35  Read the unmodified movie labels and verify camera pacing independently

[Independent HDMI observer](xodk/tests/playback/labels/README.md) learned the existing Q3 donor glyphs and read all 38,074 Q4 and Q5 numbers without a sequence prior. On five physical Q3 excerpts all 7,505 Cam Link samples classified. All 3,650 complete onset intervals matched terminal scanout, including LAN hitches. MP4 stretched an audio packet duration across a known gap. Measuring decoded block lengths recovered the 230 ms capture discontinuity. Keep those audio and video conclusions separate.

## 36  Part 2 reference access before residual decoding

[Reproduction and provenance](xodk/tests/playback/mvearly/README.md). The 32-bit tests passed 2,980,064 coordinate and allocation cases per configuration. All twelve host paths agreed with the reference over 3,102 decoded pictures apiece. Independent replay matched all six CSV summaries and the three Q3 file hashes. The smart, all-inter and wave hooks checked over 351 million prefetch addresses together. Four linked probes passed object-text and 104-byte HTTP ownership checks. These are build and correctness results only.

[Layout results](xodk/tests/playback/mvearly/RESULTS.md) argue against copying a separate tiled representation. Keep the direct GPU raster surfaces and compare early hints with the current and disabled control on the same physical workload.

## 37  Why 23.98 fps can still fail a 24 fps film

The [regular-kernel pair](xodk/tests/playback/movies/README.md#sintel-q3-highlights-the-audio-gate) reached natural end on the same Xbox, XBE and 1280x546 file with real AAC. Disk passed the declared gates. LAN failed on 30 short mixer requests totaling 640 ms and saturated the CPU in the closing titles despite 21,312 of 21,312 pictures. APU starvation remained zero. The independent 850 s LAN excerpt has capture timing gaps. The earlier excerpt and both local excerpts had steady source sound offsets. No absolute HDMI calibration has been applied. The four-run trace audit passed.

## 38  Share chroma setup without carrying MMX state across the ABI

[Paired interpolation](xodk/tests/playback/uv/README.md) reuses phase constants and handles both planes before the x87 boundary. The validated direct integer case stays on SSE1. The host i686, decoder and simulator comparisons pass. Linked replay saved 55.8 instructions on average for eligible L0 and 115.3 for average prediction. It also found 38 extra instructions on weighted edges and 68 extra on weighted 16x8. These numbers describe executed instructions on a model. The [probe identity](xodk/tests/playback/uv/report/identity.txt) and reverse-order scorer keep the physical decision separate.

## 39  Independently match sound to the displayed picture number

A prior LAN sample chose a similar sound 16 s away. [Use the picture number to bound a separate sound search](xodk/tests/playback/labels/clock.md) and record unresolved cases. The local action excerpt changed +0.12 ms across the matched ends. The LAN excerpt changed -362.56 ms, yet its median apparent video lead was only 58.96 ms. A small lead is compatible with both clocks falling behind. Host tests reproduced signed delay, drift, a gap and competing matches. The first estimator used overlapping ten-second groups on short examples and missed the simulated gap. Capping group size at a quarter of the measured span fixed it.

## 40  Locate LAN losses on the source timeline

[Paired regular-kernel evidence](xodk/tests/playback/lan/analysis.md) attributes all 439 extra Bunny refreshes and 36 of 38 Sintel refreshes to narrow intervals of the original films. The server completed both linear transfers. The hardest Bunny section consumed 22.318 CPU seconds per 19 s of media on LAN, making a 10 MiB reservoir insufficient on its own. Reprocessing the raw evidence reproduced all five timing tables. A repeated 30-case host run exercised 15 [bounded reader configurations](xodk/tests/playback/lan/README.md) including resets, cancellation, partial reads, wrap, timeouts and allocation failures. Keep measured results distinct from simulated call-count reductions.

## 41  Bound the time credit from ready pictures

[Source and estimates](xodk/tests/playback/capacity/README.md). With ten fully available picture periods and zero overhead, the archived end24 and end25 m1 traces require modeled uniform gains of 23.13% and 8.66%. The 24 fps limiter shifts from packets 553-1016 to 553-814 as speed improves. This explains the difference from the earlier 19.07% estimate for the broader span. The peak debt before acceleration represents 116.67 and 62.79 MiB of active YUV, before the application and references. The unit test compared 720 trace/overhead cases to all contiguous intervals. Real packet order, service time and presentation still require measurement.

## 42  Complete the six Q3 full-film runs

[Local and LAN Q3](xodk/tests/playback/movies/README.md#tears-of-steel-q3-passed-both-transport-checks) completed on the same regular-kernel title. Tears of Steel passed both ways with 17,616 of 17,616 pictures and no missed mixer samples. All four sound excerpts advanced within 3 ms. Six full trials produced 115,930 presentations in total. Only four passed the initial gates. Two LAN runs show why every picture and a successful return to idle are insufficient. The six raw traces passed the independent interval and mixer audit.

## 43  Use compressed lookahead in the 64 MiB guest

[Local 64 MiB experiment](xodk/tests/playback/compact/README.md). Reducing full picture storage and making audio available earlier raised the sampled minimum by 1,872 KiB in the matched eight-open comparison. The queue alone recovered most of it. Six combined boots then exercised 38 opens including a continuous 240 s plus 60 s pair. All 16,704 uninterrupted pictures reached the renderer, with 16 SDL empty transitions over the broader test set. Home navigation and return to Favourites were checked by application state. An explicit seek recovered the saved point. Automatic resume was not demonstrated. An independent same-Xbox AUTO/SIMPLE/AUTO IDCT control reproduced the desktop Part 2 checksum difference without page reuse. This establishes the tested decoder policy as a confounder. Output was 720x480 in xemu and the 128 MiB guard bypassed the experiment.

## 44  Two signed coefficients from a bounded x86 bit reservoir

[Dense coefficient kit](xodk/tests/playback/dense/README.md). Compared with the previous signed reader, two uninterrupted stores fell from 58 to 36 instructions. The captured-block comparison covered 577,366 symbols, with 28.38% fewer retired instructions and 29.66% fewer conditional branches. Dynamic PUSH/POP counts increased. Eight i686 readers passed 12,822,016 directed cases each and all 36,039 captured blocks. The corresponding x64 model matched all nine reference movies, including all 173,895 pictures. Both diagnostics linked with a single response-file difference in the MPEG-4 object and passed the reader ABI test. The 66 KiB table cost requires hardware measurement.

## 45  Distinguish the entropy and timing mechanisms in older players

[Historical cross-check](VIDEO-OPTIMIZATION-LEDGER.md#historical-designs-worth-keeping-separate). MPlayer's cache policy, VLC's delay and surface ownership checks and LAV's persistent jitter test cover different failure modes. Our application mixer deficit cannot be repaired with a smoothed clock. Carry forward the CAVLC pattern work for baseline streams, keep CABAC profiling separate, and avoid assigning the hardware multi-symbol decoder's throughput to software. This research checkpoint changes no binaries.

## 46  Keep the current H.264 prefetch after both physical replays

Chen, Li and Wei overlapped entropy work and reference retrieval in MPEG-2. In our H.264 trial (33), advancing all three planes reduced throughput 8.11% and 9.41% at 24 and 25 fps. Removing hints cost 2.43% and 4.23%. The old 23.77/25.76 fps decode averages still accumulate as much as 4.82/2.34 s of excess work. All six modes agreed on 115 checked packets per source. [Physical timings and reproduction](xodk/tests/playback/early/physical.md) separate this RAM-only Fast test from normal playback. The offline audit passed 36 runs, 108 budget rows and 192 phase rows. No change to shipping code.

## 47  Release completed inactive GPU readers in isolated builds

[Retirement harness](xodk/tests/playback/lease/README.md) and [guest evidence](xodk/tests/playback/lease/guest/README.md). Releasing inactive readers after their fences reduces simulated slot pressure. The two 128 MiB xemu builds presented 480/480 PTS each and needed 222 versus 160 fallback copies. The four paused active images at 9 s match. SDK lifetime tests and trace parser tests passed. Measure on Xbox before changing the renderer. Busy LAN intervals already have few slow draws.

## 48  Time visible interaction independently of the player

[Interaction protocol](xodk/tests/playback/labels/interactive.md) and [relinked image list](xodk/tests/playback/release/images.csv). Before the clean comparisons, bind each action to an independently received frame timestamp. The host tests rejected incorrect targets, stale motion and inconsistent PTS and recognized held and resumed frames. A Stop needs a separate idle observation. The no-counter selector can force the requested YouTube source. Only the ordinary image represents an unmodified user selection path.

## 49  Check paired chroma and B-skip at the production pitch

All four selectors in [the paired chroma timing study](xodk/tests/playback/uv/physical.md) matched each stream's 115-picture prefix and completed all timing passes with zero surface fallback. Paired UV cost 1.35% at 24 and 1.42% at 25. Spatial B-skip gained 0.40% at 25 on average but lost in both difficult intervals. Leave both disabled. The independent table checker passed 24 runs, 72 budget rows and 128 phase rows.

## 50  Bound how much LAN work can be shifted earlier

[LAN scheduling analysis](xodk/tests/playback/lan/prefill/README.md) uses the actual CPU and timing traces for all three complete Q3 pairs. At 46 ms of movable work per MiB, the contiguous 542 to 604 s interval in Big Buck Bunny needs more than the available memory. Sintel would require about 14 MiB extra compressed lead, near the point where the decoder sacrifices its own lead. The host verifier passed 360 checks and reproduced five saved outputs. Test receive cost and occupancy before assuming a larger cache helps.

## 51  Account for the traffic behind reusable half-pixels

The [reference-layout experiments](xodk/tests/playback/tiles/README.md) reproduced both historical controls, 120 phase counts and all 216 report rows. 303 independent synthetic cases exercised tap support, with three invalid captures rejected. Unions of prior requests can serve about 36% of eligible signed samples in rows. At 25 fps modeled memory traffic rises by 424 MB over 115 pictures. Even perfect store selection would add 216 MB. These are host model results. No SDK change or device speed claim.

## 52  Test weighted prediction and bound the best case across three probes

[Matched physical results](xodk/tests/playback/spatial/physical.md). The weighted-input shortcut plus spatial skip improves 24/25 fps decode averages by 0.406% and 0.692%. It slows the difficult 24 fps interval by 0.402%. Four checked 64-picture prefix signatures agree per stream. All timed passes completed. One 25 fps open failed before decoding and the retry matched prior packet digests. Across all three studies even ideal packet-level selection needs another 20.82% / 4.21% with a modeled ten-slot lead and no player cost. The audited 84 passes include 28 prefix checks. No promotion.

## 53  Isolate packet checksum cost from receive and decoder work

[Checksum kit](xodk/tests/playback/lan/checksum/README.md) and [controlled images](xodk/tests/playback/lan/checksum/controls.md). Three alternative objects passed native i686 comparison with the SDK for 70,034 payloads, 2,239 chained cases and 1,501 validation cases. The original SDK remains installed and unmodified. Reviewed GitHub issue and PR history and checked the five linked PEs. No host-only result qualifies this for the Xbox or as an upstream change. The offline profile parser separates the NIC, socket copy, stream and codec callers.

## 54  Separate fragment waits from H.264 reconstruction

[Stream controls](xodk/tests/playback/stream/README.md). A packet can be delayed before decoding even starts. The isolated instrumented lanes share one transport mutex, preserve validation and wait for worker completion before logging. A controlled host fixture compared every simulated byte, exercised seek, failures and lifetime and needed 34 versus 26 synthetic range requests. Both new PEs passed the linked ABI gate. This is no physical throughput claim. Credits to FourthTube and ThirdTube remain with the integration.

## 55  Verify Q4 sound against scanout and the HDMI receiver

[Q4 film series](xodk/tests/playback/movies/README.md). Both Bunny runs ended naturally with all 19,037 pictures. Disk held perfect cadence with 70.04% mean CPU busy and zero shortages. LAN reached 29.8695 fps with 99.233% correct holds but missed 2.795 s of mixer requests. The Cam Link sound progression lost about 1.28 s in the final recorded window without receiver timestamp gaps. Rechecked all eight complete runs.

## 56  Recover full LAN playback for Sintel at Q4

Both [Sintel Q4](xodk/tests/playback/movies/README.md) runs delivered all 21,312 pictures and every interval had the expected hold. No empty queues or audio shortages. The matched excerpts each had 47 sound windows and 2.3 ms offset spread. The busiest LAN five seconds still used 99.84% CPU. Ten complete traces passed the offline integrity checks.

## 57  Finish the six Q4 full-film trials

[Physical full-film trials](xodk/tests/playback/movies/README.md). Tears of Steel Q4 delivered all 17,616 pictures and all 17,615 holds in phase on both routes. Mean CPU busy was 54.81% local and 56.80% LAN. The peak bitrate second used 68.94% and 74.35%. Both excerpts contained 47 continuous sound matches. Their offset spreads were 2.1 ms and 2.3 ms. All six Q4 workloads completed naturally on one boot. Only LAN Big Buck Bunny Q4 failed the movie gates.

## 58  Find a 64 ms audio deficit inside a 29.998 fps run

[Physical full-film trials](xodk/tests/playback/movies/README.md). Disk held all 19,036 intervals correctly with zero mixer misses. LAN presented all 19,037 pictures, but five holds departed from the target between indices 16,823 and 16,858 around 561 s. Three short mixer requests sum to 3,072 sample frames, or 64 ms. The credits at 586 to 605 s and the 599.6 s bitrate peak ran at 30 fps. Both captured intervals, at requested offsets 417 and 584 s, missed the earlier problem. All four continuous 25 s captures have sound offset spans of 2.1 ms or less. The full trace remains decisive.

## 59  Measure the reserve from Sintel Q5

[Physical full-film trials](xodk/tests/playback/movies/README.md). Both complete Sintel Q5 runs held all 21,311 intervals in phase, with no queue, mixer or device shortages. Mean busy was 48.17% on disk and 51.14% on LAN. At peak bitrate it reached 72.07% and 86.20%. The busiest LAN five seconds used 88.61% instead of 99.84% at Q4. Both 25 s excerpts requested at 191 s had 47 sound matches and an offset spread of 2.1 ms. Median apparent video lead was 64 and 60 ms.

## 60  Complete all eighteen full-film trials

[Physical full-film trials](xodk/tests/playback/movies/README.md). Tears of Steel Q5 held all 17,615 intervals in phase on each route, with 52.26% CPU busy locally and 53.86% over LAN. The bitrate peak used 64.89% and 70.66%. Both receiver excerpts had 47 sound matches, 1.1 ms offset span and no timestamp gaps. Across the complete matrix all 347,790 expected pictures reached scanout. All eighteen finished naturally. All nine local runs and five LAN runs passed. LAN Bunny failed at all three qualities, and LAN Sintel at Q3. None of these results alone qualifies the ordinary Release image.

## 61  Tie the encoding guide to complete local and LAN results

[Encoding guide](BLURAY-ENCODING.md#full-movies-on-the-experimental-player) and [ceiling report](VIDEO-CEILING.md). Retain the conservative ordinary-build advice and tie each experimental recommendation to a measured quality, file, transport and source resolution. The full-height 30 fps run is a different load from 24 fps scope footage. Peak bitrate alone did not identify the Q5 LAN failure. Packet selection estimates do not imply a hardware limit.

## 62  Prove full-movie delivery independently of title instrumentation

[Clean Release results](xodk/tests/playback/release/ordinary.md). All 19,037 labels were readable and in order. All 19,035 interior intervals took two refreshes. The capture had no timestamp gaps. 1,242 acoustic windows matched with 17 ms change in progress and 49.69 ms median apparent picture lead. Deep mute checks passed on 112,353 comparable windows, including a separate positive control. Four subsequent launches, eight seeks, pause, resume and physical Stops returned normally. Three local seeks exceeded the visible one-second goal. Absolute A/V calibration remains open.

## 63  Verify the HDMI reader against a complete instrumented movie

[Paired Release images](xodk/tests/playback/release/ordinary.md#independent-cost-of-the-counters). The second complete HDMI capture yielded all 19,037 source IDs again. All 19,035 complete holds agreed with the internal display receipt intervals. The measured image used 1,392,640 more preloaded bytes. No observed display penalty at 30 fps. No shortages in 30,438,400 verified mixer frames. Neither capture establishes absolute lip sync or a zero CPU penalty.

## 64  Reject a faster seek with uneven recovery

[Shorter seek preroll](xodk/tests/playback/labels/seek/README.md) reached all targets in 599 to 937 ms on the Cam Link. The measured controls took 727 to 1,281 ms. Across the four seeks, eight of 116 intervals just after landing were uneven. Preserve the original buffer. A separate 91% seek improved inside the player from 685 to 451 ms with no late-interval sound or cadence penalty, illustrating why the earlier target also matters.

## 65  Measure lwIP alternatives on the regular Xbox kernel

The [physical checksum trials](xodk/tests/playback/lan/checksum/physical/README.md) compare four implementations with the same Bunny Q3 tail on the 128 MiB console. The best improved a matched 25.48 to 25.69 fps. Two Q5 seeks reduced total mixer loss from 448 to 299 ms on the hinted implementation. Both still starve. Keep this experimental pending reverse pairing and driver attribution. Each regular-kernel trace has a measured XBE and receipt hash.

## 66  Audit movie timestamps and timer scope

An independent sum of [all eighteen receipt rows](xodk/tests/playback/movies/movies.csv) gives 13,550.217 seconds and 347,790 pictures. The 11 ms maximum on Bunny LAN Q3 covered av_read_frame. The worker can spend longer on individual receives. The Sintel Q5 samples each covered 25 seconds near 191 seconds. This clarification does not change any measured result or acceptance decision.

## 67  Tie movie guidance to the clean HDMI replay

[Ceiling report](VIDEO-CEILING.md) now links the independent full-movie HDMI run, both control seek routes and the shorter-buffer regression. [Encoding advice](BLURAY-ENCODING.md) distinguishes the location of five uneven display intervals from whole-trial mixer losses. A pass on all single-run gates qualifies a source for repetition. Release criteria still include reliability and calibrated sound.

## 68  Compare paired VLC, early motion hints and batched HTTP

[Seven Q3 receipts](xodk/tests/playback/lan/tuning/README.md) use the same 570 ordered pictures from 586 to 605 s over LAN. The two token readers raised the matched 25.48 fps to 25.71 and 25.73. Batched HTTP reached 25.84. Early prefetch and the no-prefetch control were a single refresh apart with different queue limits. All failed the mixer gate. Evaluate a combined build separately.

## 69  Price XODK profiling on a saturated LAN workload

[Physical OXOS bracket](xodk/tests/playback/lan/profile/README.md). The same Q3 challenge lost 2.12% under OXOS without sampling and a further 4.86% with the short capture. Coefficient decoding remains the largest group. Caller hints put 97 of 213 memcpy samples near HTTP ring transfers. Reboot verified the original title hash and closed debugger before additional acceptance tests.

## 70  Identify a pre-decoder YouTube availability failure

The [observer](xodk/tests/playback/stream/status.md) put the 720p24 and 720p25 failures at player validation. The last 480p30 selection specifically returned LOGIN_REQUIRED. End live testing without further requests. The existing transfer cap experiments have host and binary checks only. Keep the in-memory experiments and the earlier live evidence distinct.

## 71  Measure the draw-time budget against the High profile shortfall

[Matched physical H.264 charts](xodk/tests/playback/charts/README.md). Normal High showed every picture but ran at 21.930 and 21.776 fps. Both routes slowed most at 22.625 s. Only 10 and 13 draws needed the CPU copy. Even eliminating every measured draw would leave over five seconds to recover. Both Baseline charts ran at complete 3:2 cadence with no missing mixer frames. The phase script also found zero wrong intervals in the full local Bunny Q3 and Sintel Q3 receipts.

## 72  Retire inactive video readers after the NV2A fence

The [physical fence test](xodk/tests/playback/lease/physical.md) reduced draw time 40.1% in a matched 600-frame Bunny prefix and lowered whole-console busy from 76.69% to 71.72%. Each full captured prefix had zero busy sets and zero unexplained copies. With a short AVC chart, 12 copies fell to eight, insufficient for sustained 24 fps. Both builds reached EOF and later handled physical Stop. Keep the change isolated until ownership, picture content and longer playback are separately qualified.

## 73  Combine exact token decoding, bounded HTTP batching and checksum hints

The [combined Release diagnostic](xodk/tests/playback/lan/combined/README.md) kept all 1,288 Q5 interior stress intervals at two blanks with zero mixer loss. Bracketing control seeks lost 448 and 363 ms. The Q3 Bunny bottleneck improved 4.03% at the same queue depth. Sintel Q3 recovered normal hold lengths in the measured span yet missed 64 ms across the trial. The link checker matched all 713 lines and rejected eight mutations. Proceed to full Q5 on the same LAN file.

## 74  Reproduce the ordinary Release control before changing three objects

[Ordinary combination](xodk/tests/playback/lan/combined/ordinary.md). The first control relink changed 826 instruction bytes because the output name shifted the import table. Restoring the original basename recovered a byte-for-byte match across 17,263,104 bytes. The standalone recipe reproduced the tested link arguments and rejected seven malformed variants. The clean image 81996438 passed both PE and HTTP layout checks. It remains a test candidate.

## 75  Reconcile receiver evidence and playback costs

The [timeline](VIDEO-OPTIMIZATION-LEDGER.md#performance-timeline) now includes independent HDMI, regular versus OXOS, matched High, fenced retirement and combined LAN trials. [Receiver-pressure evidence](XODK-UPSTREAM-CANDIDATES.md#receive-buffers-under-load) distinguishes a completed HTTP body from continuous sound. Preserve the existing counter proposal without inferring a generic SDK win or diagnosing a historical disconnect.

## 76  Sustain Q5 Bunny across a complete network playback

[Complete wired Q5](xodk/tests/playback/lan/combined/full/README.md) passed on the combined measured Release. All 19,037 pictures, 19,036 two-refresh holds and 30,438,400 monitored mixer frames arrived. The earlier file had 21 dry queues, 64 ms of missed mixer audio and five cadence deviations. Three separate Cam Link excerpts agreed on 2,247 of 2,247 interior intervals. Relative sound progress changed by at most 1.12 ms within each. Review the separate calibrated sync requirement before production.

## 77  Keep the LAN recommendation conditional on the exact candidate

[Encoding guide](BLURAY-ENCODING.md#full-movies-on-the-experimental-player) now gives the original and later image outcomes side by side. The rough equivalent of one frame budget is still consumed every 33 ms at peak. Use local Q3 on comparable hardware when possible. Playback for other films, protocols, filtering and audio tracks needs independent qualification.

## 78  Confirm every interior Q5 tail interval with the clean XBE

[Clean physical LAN tail](xodk/tests/playback/lan/combined/ordinary.md#regular-kernel-physical-confirmation). Cam Link recorded 3,043 consecutive source numbers through EOF and all 3,041 interior intervals at two refreshes each. All 202 sound windows matched and 23,400 overlapping comparable windows passed the deep-mute screen. The previous full Q3 result reproduced byte for byte. Preserve the full-film, clean-tail and calibrated acceptance distinctions.

## 79  Restore the console and record the January 1 decision

The [morning report](PLAYBACK-MORNING.md) records the best confirmed settings and the next five experiments. The regular kernel and original installed XBE were verified. The private HTTP server stopped. Ownership checks found zero unknown entries. All 2,917 temporary entries were removed, and the original hash, absence of the scratch folder, four S3 receivers and a responsive Play screen were verified. The installed clock still reported a June 2026 date after boot. Neither firmware nor dashboard settings were edited. Originals passed a final digest check. Local checkpoints only.

## 80  Bind the clean excerpt to its own recording and coverage

[Offline LAN cross-check](xodk/tests/playback/lan/combined/audit_lan.py) reproduced 2,247 independently checked interior HDMI intervals for the measured film and 3,043 visible source IDs on the clean tail. Seven deliberate mutations failed as intended. The 18-film and single-film audits, movie and clock tests, trigger matching, profile reader and combined object verification also passed. Preserve the distinction between the recorded observations and a new physical rerun.

## 81  Integrate the ordinary XODK Release on January 1

The new local branch starts from `5da0f88d57`. Its only change since the common base was the direct S3 and Cam Link guidance. The complete 81-commit experiment remains at `ffd0db7ff7`. The [lab archive](xodk/tests/playback/) and [technical ledger](VIDEO-OPTIMIZATION-LEDGER.md) retain successes, negative controls and reproduction paths. In particular the archived patch-based recipes target the earlier sources. Do not run them over the integrated code.

* `ba4ccd0f0d` serializes YouTube ranges without exposing trial formats. `c3d02d8a73` and `e8655057c8` integrate the display schedule, disk queue, MPEG-2 storage and three-set GPU binding. Hold the frame time base constant on the render thread. Keep small budgets on their old picture handoff, preserve the original audio ceiling and allow partial MPEG-2 pools.
* `9045bfe014` and `92e457de48` bring the LAN path and all 14 decoder, AVIO and GPU objects into ordinary Release. An initial compile failed because the MPEG-2 source needed its own title-budget include. `852b8e1c65` fixed that dependency and pinned the binder headers. The fresh MSYS2 and Ninja build used existing verified SDK and FFmpeg inputs. No manual link step.
* The [executable audit](xodk/tests/playback/integration/README.md) matched all 356,073 non-relocation bytes, both LAN disassemblies, the active TCP route and the 104-byte class on both sides. The PE and XBE code digests matched. An incremental build at `8016b19be5` retained all 14 object hashes and the same PE code section after path and packaging checks. The complete files differ. Keep the fresh image `d508013e` as the acceptance subject.
* The read-ahead mock passed cancellation, timeout, exact seek recovery, refusal and wrap tests. The production headers passed host cadence, 64-bit seeking and disk alignment checks. `9eee3e0d35` adds a Q5 full-film threshold and independent screening of unnumbered films. The existing Q3 and Q5 tail sound rows reproduced, including positive mute controls.

## 82  Establish a clean main control before timing the new build

The regular-kernel 128 MiB console played the entire Q5 LAN source under unmodified `5da0f88d57` with real audio. Its HDMI recording shows all endpoints and 18,646 of 19,037 pictures. There were 65 jumps, 391 missing numbers and 67 holds of at least 100 ms. A 634.5 s source span took 662.664 s. Nine of the 8,292 two-refresh holds crossed a missing ID. Only 8,283 of 18,644 interior holds were both consecutive and correctly timed. Keep these counts separate. Four scorer tests cover perfect playback, hidden misses, slow playback and invalid observations.

The opt-out configuration also compiled nine affected translation units including the plain HTTP reader, factory, render, player and YouTube consumers. This is compile evidence only.

## 83  Complete the ordinary Release Q5 LAN comparison

[Matched physical HDMI recordings and measurements](xodk/tests/playback/integration/results/README.md) replace the clean tail extrapolation. The original 733 MHz machine on its regular kernel showed every one of the 19,037 source numbers and every one of 19,035 complete interior holds lasted two refreshes. Main had missed 391 and taken 28.16 additional seconds. The integrated run had zero deep-mute observations across 113,025 comparable windows and a positive injected control. Keep internal counters on the measured XBE and leave absolute sync open. The candidate returned to idle naturally and twice more after successful forward/backward seek, pause and resume cycles with direct S3 Stop.

The new scorer and negative tests are in `52844289dd`. The tested XBE is `d508013e` from `852b8e1c65`. `92ec44ca5b` added automatic packaging checks and codec notices. `5299898512` marks historical lab overlays separately from the current source. A full link of the opt-out build is needed because a disabled reader can retain its 104-byte layout while losing its nontrivial destructor.

## 84  Bound waits for a full presentation queue

The original integration watched the final draw only once the worker queue emptied. If the renderer stopped taking already-due pictures, a full timed queue could prevent that transition. A progressing wall clock could also keep the playback clock watchdog satisfied. With a stopped display, the host simulation reached its 60 s cutoff on silent pre-EOF, queued A/V EOF, declared and unknown audio tails and a sparse stream. A renderer progressing once per three seconds could instead time out too early.

Count time only while a due picture blocks a worker wait. Reset on presentation progress, seek, pause, a future timestamp or leaving the wait. The [production-method host test](xodk/tests/playback/integration/test_handoff.py) passed all 15 cases. A silent 5 + 1 backlog failed cleanly at 4,001 simulated ms. A picture due at 40 seconds waited until 44,001 ms. A 15-second slow drain completed. This is separate from the historical HTTP layout freeze. Never inject these deliberate stalls on a live dashboard. Repeat the full hardware check on the revised executable.

## 85  Reproduce the release and distinguish all three HTTP layouts

Start with n9.1 from a fresh source archive (SHA-256 `0ac7c9b9806b58eda00a528dcba316a2f33d291d949438900efa811d04b051bd`). Two build jobs under MSYS2 took 184 seconds. Use the MSYS2 patch package to avoid Git's different temporary mount. The driver wrote the relative prefix's source marker. All 14 adapter COFFs matched the deterministic control. A separate clean checkout of `92ec44ca5b` built from these libraries without a manual link. Its XBE `44ab4d9e` and the first hardware candidate `d508013e` had identical executable sections (`7d17b3cb`). Asset comparison identified CRLF in the existing lwIP notice and the two newly packaged notices. No code change from refreshing the dependencies.

CMake now exports its resolved choice instead of relying on an exact spelling in the cache. The original packaging check at `92ec44ca5b` wrongly expected the opt-out build to return to main's 96-byte class. The full opt-out Release link still allocates 104 bytes and closes the socket at offset 12. Its trivial reader skips the nontrivial destructor. Recognize this third case explicitly and require it in the opt-out build. The checker passed plain main, active buffered and disabled buffered-layout controls, and rejected the active image when asked for unbuffered. The alternate link is a host inspection, without a physical fallback claim.

## 86  Repeat the full Q3 local acceptance before changing the player

The matching initial HD integration showed all 19,037 numbers of the 607,868,280-byte local Q3 copy after hash verification. All 19,035 interior holds were two refreshes. No deep mute in 112,966 active windows. Matched sound progress changed by +16.75 ms. Median and p95 apparent picture lead were 55.05 and 61.14 ms. Leave absolute sync open. On two additional opens all four seeks progressed and both pauses, resumes and direct S3 stops succeeded. Three local seeks took longer than one second. The [control rows](xodk/tests/playback/integration/results/controls.csv) preserve those failures.

Executable identities for both prefixes and HD and SD builds are [recorded separately](xodk/tests/playback/integration/results/builds.json). `9b89aaaaae` fixes the HTTP opt-out check. The revised HD executable section after `62bde560af` reproduced across the installed and freshly built n9.1 archives. Test that revised image independently of the first two successful films.

## 87  Reproduce the final XBE and repeat the critical full-film test

An export of `9b89aaaaae` with no Git metadata produced a different executable even though all 14 optimized sections and both LAN checks passed. The generated version was empty. Restoring access to the matching Git revision and repeating the normal build produced an exact 1:1 XBE match to the console image. Preserve the build epoch and abbreviated revision when comparing results. The host PE retains differing debug data.

On the regular kernel the [post-watchdog test](xodk/tests/playback/integration/results/README.md#final-hardware-candidate-after-the-renderer-timeout-fix) repeated the full Q5 result. Every source label arrived in order and every measurable interior interval had the intended length. Zero deep mutes in 112,962 active windows. Picture lead p95 was 51.81 ms before calibration. Two more opens and four visible seek landings passed with two pauses, resumes and direct S3 stops. The complete capture and action sidecars stay private.

## 88  Screen complete 24 fps scope films on the same clean image

[Sintel Q4 and Tears of Steel Q3 over wired HTTP](xodk/tests/playback/integration/results/README.md#scope-films-over-wired-http) both completed. Use only identifiable motion for timing. All 15,482 and 12,590 matched holds lasted two or three refreshes, all linked pairs alternated and neither active-sound screen detected a deep mute. At the one-second peaks, 24 of 24 Sintel and 17 of 24 Tears holds were measurable. These encodes have fewer lines than full-height 720p. Neither capture supplies full source-ID proof. The previous instrumented runs remain separate evidence.

## 89  Keep FTP loss separate from decoder or controller failure

After three clean LAN films, including every byte of the last HTTP response, the second Q3 FTP transfer and hash verification slowed from 159.77 to 231.07 s. The next FTP open and HTTP controls timed out before playback. Direct S3 moved the menu. The controller launched the verified Q3 from the beginning. [Continuous HDMI evidence](xodk/tests/playback/integration/results/README.md#final-local-playback-during-network-loss) showed a perfect full picture sequence and return to Watch. The network remained down after EOF. Exit brought up the original dashboard, verified by hash. Relaunching the exact same release restored the controls. Repeat seeks worked with three local latency failures. Avoid another large FTP readback in this session. Preserve the completed SHA and check ownership, size and a bounded tail before retiring the scratch copy. Keep network attribution open.

## 90  Keep the codec and online exceptions visible

The [matched chart tests](xodk/tests/playback/integration/results/README.md#companion-tests) separate a 24 fps Baseline success from a High profile result of 21.90 and 21.54 visible fps. MPEG-2 Main delivered every picture yet missed the 95% pacing gate on both routes. The same 720×404 local source showed 600 of 600 numbers on HD and default SD output. Both main and the final candidate reached local YouTube subscriptions but failed anonymous search and play on the stale clock. No live stream was decoded. The temporary server stopped.

After the ownership, full incoming SHA-256, length and bounded tail checks, the temporary Q3 copy was retired. The installed dashboard XBE matched its pre-test digest before and after removal of the 2,884 verified entries. Zero unknown files. The live Play screen responded to direct S3 down and up. All four receivers reported active USB. The firmware, dashboard XBE, installed settings and clock were left in place.

## 91  Reconcile the open-film policy and reproduce the guide

The final physical checkpoints are `1426789eaf` for Q5, `dbe93b0be3` for the 24 fps pair, `d902e04448` for Q3 during loss of connectivity and `66c9641686` for the codec controls and restoration. Integration commit `415af6b7be` incorporates main through `f8187fb769` and its open-film policy. No player or SDK change came from that update. Keep the experimental series ending at `ffd0db7ff7` intact.

Rechecked the [reference file identities](xodk/tests/playback/movies/README.md#reference-input-preparation) and verified short excerpts of all four [guide commands](BLURAY-ENCODING.md) from the approved masters. Input-side seeking into the Blu-ray transport stream produced reference-picture errors. Decoding through the lead-in with output-side seeking eliminated those errors. The resulting examples decoded at 1280×720p30, 1280×546p24, 720×306p24 and 1280×546p24. These are host smoke tests. The console comparisons used the complete hash-identified encodes with aligned audio.

## 92  Separate readiness for review from release acceptance

The [integration review](PLAYBACK-RELEASE.md) compares clean main and final hardware images, with raw measurements separated from the instrumented player. The post-integration checks covered all 15 host handoff cases, seven HDMI analysis tests, seven whole-film summaries, 48 control actions, six codec charts, both displays and the retained 18 full counter traces. The negative control still fails as expected. Guide and source provenance are in `b9d4983c81`. Keep the network outage unassigned, repeat the transfer in isolation, calibrate the capture chain and address the local seek failures before a release decision. No SDK proposal results from this combined comparison.

The remaining entries record January 1 private qualification on `release/beta2-candidate` through `99f6bcb777`. Commands involving additional test code require that local checkout. See the [handoff](CODEX-HANDOFF.md) for the public control and exact freeze. The Xbox used Ethernet and the Windows sender used Wi-Fi throughout this series.

## 93  Reproduce the outage with the movie player idle

The integration reached main at `3b865ac09c` via PR #119. A fresh HD Release from this merge produced XBE `23776ce108e29922d4468afafcc2cbb2c2dbbd18c59cfac40b2a25f971287948` with the previous hardware image's executable section `f69889d0`. A separate private test install used the exact original `34925daf` XBE, regular kernel and 128 MiB hardware. The Xbox was wired. The Windows laptop used Wi-Fi to reach the same LAN.

With no playback started since launch, FTP uploaded [Bunny Q3](xodk/tests/playback/movies/verified.csv) in 108.324 s. Full readback took 82.037 s with an 18.108 s gap near the end. Both SHA-256 values matched. A space query eventually returned on the existing session. Opening a new session timed out. The Xbox missed all four ping requests after four initial successes. Both FTP and HTTP were still unavailable a minute later while the gateway answered. Direct S3 input opened the power dialog. Choosing Exit brought back the installed dashboard and network access. Decoder work is unnecessary for this failure. Ownership remains open.

The [offline driver probe](xodk/tests/network/bulk/RESULTS.md) tests specific interrupt interleavings. It does not establish incidence. XODK issue [#15](https://github.com/kooscode/xodk/issues/15) concerns an FTP library. A January 1 issue and PR review found no matching NIC report. Keep diagnostic variants and any driver experiments separate from candidate code.

## 94  Observe XODK retiring a transmit buffer before DMA ownership

On the 128 MiB Xbox the [paired FTP sequences](xodk/tests/network/bulk/RESULTS.md) found three premature retirements with observation alone and zero with just TX publication guarded. In the separate [standalone title](xodk/tests/network/bulk/RESULTS.md#eliminate-omega-and-file-io), two more occurred while *receiving* bulk data. This is a real SDK issue independent of the application, disk, FTP, checksum override, video worker and codec. Both affected transfers still verified. The first stalled Omega connection had reached the FTP banner wait after TCP connected. Track the outage separately from the proven race.

The remedy follows the SDK's shared-card IRQL precedent. Only the pending count, VALID bit and NIC doorbell are guarded. The versioned Release override is removable and leaves the SDK alone. Do not ship RX changes or increase the buffer pool on this evidence. The clean trial XBE `21bca8806b933ba43c915a0556973394f8e8dce159ad663cdaafde0f0083e260` passed the final PE/XBE text comparison, 14 decoder objects, active checksum path and new linked-code check. In that PE the two kernel calls at 0x6bca5 and 0x6bccb enclose pending at 0x6bcab, VALID at 0x6bcb8 and kick at 0x6bcbf. No observer. See [upstream candidate 9](XODK-UPSTREAM-CANDIDATES.md#transmit-descriptor-ownership).

## 95  Measure the receiver and reject the first seek change

The [standalone timing reference](BETA2-CANDIDATE.md#controls-and-timing) played 14 matched flashes and bursts on the 128 MiB console, normal kernel at 720p60. All 14 were found, no irregular refreshes or audio gaps over 5 ms. Raw picture lead was 53.80 ms median. After accounting for the measured static-voice cursor and scanout latch it was 53.07 ms with 0.09 ms median absolute deviation. This is the shared audio and display path including the recorder. It cannot certify absolute HDMI timing. Do not add 54 ms of compensation to Omega on this evidence. The [two-hour test tools](BETA2-CANDIDATE.md#two-hours-over-http) use verified open inputs, check both byte boundaries and enforce sequential pictures across wraps.

The [longer post-seek check](xodk/tests/playback/labels/interactive.md#check-the-whole-recovery-window) found 589/589 correct complete holds on clean main versus 586/586 on a GUI idle experiment. Both missed three of four 1 s response deadlines. Restoring the idle hint after clearing the local seek queue and permitting waits behind a passive modeless seek strip has too little effect. Discard those changes. Keep testing motion after landing, especially through dense credits.

## 96  Verify clean NIC recovery and relative sync

With the [guarded clean XBE](xodk/tests/network/bulk/RESULTS.md#uninstrumented-driver-only-gate), the file upload and readback completed with verified payloads and 205/205 echoes. The earlier 18.108 s receive gap did not recur (58 ms maximum here). New control socket, banner, login and HTTP succeeded. The standalone paired test in 1eaa1da found two premature retirements in 642,074 TX descriptors versus zero in 642,184. One successful clean recovery cannot close the outage investigation.

Over HTTP, the 30 s simultaneous flash and burst MP4 `de30a7257c253d0210be04425adb4cca4479467d24c0b1b6d7da8aa9927a863b` yielded a 54.04 ms raw median picture lead on the same clean build. After subtracting the standalone estimate, the median was +0.97 ms, absolute p95 2.36 ms, range +0.89 to +2.99 ms and first-to-last difference −1.12 ms. All 14 events passed. Capture SHA-256 `c8b3a0a765d097aaabebbb2aa509788f6765fff28118bcc891bcf0fead878152`, reference `43c2c05dd4a64d6c28ec855a2acc07ccebba02c157dbd1e500f6ec3883079b8f`. Keep application timing unchanged. This relative receiver measurement must be checked for repeatability across sessions.

## 97  Shorten local refills without starving dense scenes

A normal seek pays to decode from the previous keyframe and refill both queues. A complete, validated MP4 sample index allows a narrow optimization after an active local seek. For 1280×720p30 MPEG-4 Simple with stereo AAC-LC 48 kHz and the disk reader, check 61 consecutive video entries. When the next two seconds span at most 3 MiB of interleaved data in the 4 MiB reader, permit restart at 135 ms of audio and four pictures. The normal gate always remains available. Leave the normal high water mark, decoder quality, preroll from the previous keyframe, movie startup, resume, paused seeks, other streams and network playback alone. The span predicts demand, not every decode cost.

The measured spans were 2497 / 2186 / 7856 / 697 KiB. Same physical setup as entry 95. Inspect each [complete hold through the next request](xodk/tests/playback/labels/interactive.md#check-the-whole-recovery-window). Times in ms include the receiver. The linked measurements pin input, XBE and recording digests.

| Trial | 68% | 13% | 88% | 28% | Correct holds |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Main](xodk/tests/playback/integration/beta2/README.md#controls) | 1271 | 1049 | 1093 | 812 | 589/589 |
| [180/300 ms](xodk/tests/playback/integration/beta2/README.md#controls) | 1010 | 859 | 978 | 633 | 600/607 |
| [135/345 ms](xodk/tests/playback/integration/beta2/README.md#controls) | 957 | 814 | 1031 | 581 | 614/622 |
| [135/full, temporary normal decode priority](xodk/tests/playback/integration/beta2/README.md#controls) | 935 | 815 | 1110 | 544 | 608/608 |
| [135/full, original priority](xodk/tests/playback/integration/beta2/README.md#controls) | 962 | 828 | 1119 | 599 | 606/606 |

The first two dense reductions passed the first second yet slipped after two more seconds. Reject them. Normal priority only during refill saved 9–55 ms in a single comparison and still missed the dense deadline. Retain the original priority. The 135/full policy saves 309, 222 and 214 ms in the three moderate cases. Credits remain above the 1 s target. Fifteen existing host checks, twelve new state transitions and the [61-position policy tests](BETA2-CANDIDATE.md#controls-and-timing) pass. Verify on the packaged XBE before making any release claim.

## 98  Freeze and check the private release image

From a separate clean checkout of 24f10dd849, the normal build produced [the private candidate](BETA2-CANDIDATE.md). Its executable section matches the incremental 135/full build while the embedded revision, XBE hash and package identity are distinct. Host cadence, disk, allocation, worker, seek, HTTP faults, timing reference and capture scoring suites passed. Reconfirmed the large upload and readback on the exact XBE, including a new banner and authenticated service calls. The 14-event movie clock test differed from the earlier guarded run by about 8 ms. Keep this uncertainty in any comparison. No profiling or per-frame instrumentation shipped.

## 99  Requalify the complete Q5 movie after the driver change

The [frozen candidate](BETA2-CANDIDATE.md) launched Bunny Q5 from the isolated library over wired Xbox HTTP with stereo AAC. The same title had already passed bulk FTP. It returned to idle without input. [HDMI](xodk/tests/playback/integration/beta2/README.md#numbered-film) yielded 19,037/19,037 numbered pictures and 19,035/19,035 complete two-refresh holds, no internal uncertainty or skipped ID. Source speed 1.000004×. The [sound screen](xodk/tests/playback/integration/beta2/README.md#numbered-film) found zero deep mutes in 113,021 active overlapping windows and caught the injected control. [Clock match](xodk/tests/playback/integration/beta2/README.md#numbered-film) covered 1,244/1,269 windows with 16.88 ms change in waveform progress and 71.79 ms raw median picture lead. A different session's static reference would put the median near +19 ms. That estimate inherits session uncertainty. No application timing change. These are clean external observations, with no mixer counters.

## 100  Finish two hours, then catch the mute outside the stable windows

[The full endurance result](BETA2-CANDIDATE.md#two-hours-over-http) includes 216,000 consecutive pictures, both byte boundaries and natural completion. Reject a perfect playback claim. Two identical timestamp pairs and one pair separated by 0.2 microseconds in the receiver prevent timing five holds. The three locations still decode to sequential labels with two samples apiece. Separately, one 250 ms hold and a 66.7 ms recovery hold were accompanied by 250 ms of silence that a stable-window detector excluded. The same source pair was ordinary ten previous times. An added 50 ms offset-step warning located exactly one −256 ms jump. Eighteen host controls pass. Keep a future high-resolution server stall log and paired audio queue telemetry outside the ordinary acceptance build.

## 101  Separate reliable cadence from an interrupted audio match

The same private XBE subsequently completed Bunny Q3 from disk, Sintel Q4 and Tears of Steel Q3 over HTTP, returning to idle after each. [Q3](xodk/tests/playback/integration/beta2/README.md#numbered-film) reproduced 19,037 unique labels and 19,035 exact holds. [Tears](xodk/tests/playback/integration/beta2/README.md#film-cadence) passed all 12,633 identifiable interior holds and 12,284 adjacent phase pairs. The waveform moved 18.25 ms over the film with no offset step above 10 ms.

[Sintel](xodk/tests/playback/integration/beta2/README.md#film-cadence) appeared clean on all 15,448 clock-bracketed holds. But the sound clock stepped −725.25 ms. The stereo recording included about 700 ms of near-silence while the source was active. Independent [spatial matching](xodk/tests/playback/integration/beta2/README.md#interruptions) recovered every sample in that four-second window. [Frame 19,037](xodk/tests/playback/integration/beta2/README.md#interruptions), source 793.208 s, held for 74 ticks or 1,233 ms from receiver 797.430 s. The next 20 pictures appeared for one tick each before normal phase resumed. That costs 42 refreshes or 700 ms. Audio continued for about 600 ms after the picture stopped. A second search of 360 samples against the entire source agreed. This is a real failed run despite zero failures among automatically bracketed holds. No skipped ID in the affected interval. The independent method also confirmed the [two-hour hold](xodk/tests/playback/integration/beta2/README.md#interruptions).

The earlier control had ordinary cadence at the same Sintel picture. Older measured traces show CPU headroom at both source positions. The title remained reachable and the HTTP request completed. A blocked read would fit the audio draining after video stopped, but neither the LAN nor a title wait is isolated by these captures.

## 102  Trace the second Sintel hitch from the other end of the wire

Same uninstrumented candidate, bytes, RAM and video mode. [Local disk](xodk/tests/playback/integration/beta2/README.md#film-cadence) completed with 15,469/15,469 identifiable two- or three-refresh holds. All 15,297 phase pairs alternated. Source progress changed 22.5 ms across the sound matches. With a passive sampler on the Windows HTTP server, [the LAN repeat](xodk/tests/playback/integration/beta2/README.md#film-cadence) showed 15,455/15,462 normal holds and 15,280/15,289 alternating pairs. No capture timestamp breaks. Frame 19,037 took two ticks in [both](xodk/tests/playback/integration/beta2/README.md#interruptions) [replays](xodk/tests/playback/integration/beta2/README.md#interruptions). The new fault occurred much earlier.

* At 185.125 s, [picture 4,443](xodk/tests/playback/integration/beta2/README.md#interruptions) lasted 51 ticks (850 ms) versus [two on disk](xodk/tests/playback/integration/beta2/README.md#interruptions). Pictures 4,444–4,463 then appeared for one tick each. [Sound](xodk/tests/playback/integration/beta2/README.md#interruptions) lost 298.75 ms between matches. There were 28 consecutive stereo 10 ms windows below −90 dBFS. The source was quiet but above −64 dBFS nearby. To reproduce use [gap_frames](xodk/tests/playback/integration/beta2/README.md#interruptions) with capture start 188, source start 183.5, duration 5. Only 270/300 samples resolved on LAN and 269/300 locally. The hold and catch-up lie inside the resolved samples.
* [Server counters](xodk/tests/playback/integration/beta2/README.md#interruptions) come from Winsock SIO_TCP_INFO version 0 on the sending socket. Sample about every 100 ms. Record completed payload bytes after each successful 64 KiB write. Time zero is camera process arming, which precedes first receiver PTS. Keep the clocks separate. At +187.923 through +190.684 s, 26 samples showed 60,030,976 bytes submitted and a 64,440-byte send window. Retransmissions rose from 123 bytes at +187.814 s to 67,427 bytes by +190.794 s. Then the first timeout episode was visible and writes progressed again. Three timeout episodes and 242,466 retransmitted bytes over the payload request. All 510,951,645 bytes were sent. Neither submitted bytes nor a subtraction of wire counters gives the Xbox read position.
* The frozen write falls inside source picture 4,462, only 19 frames past the held image. This is strong evidence of a transport stall near the interruption. It does not locate the loss on either device, the wired segment or Wi-Fi. The connection survived. The [XODK transmit publication fault](xodk/tests/network/bulk/RESULTS.md) was demonstrated independently. Do not assign this hitch to that fault, or count it as the minute-long FTP outage.

A PyAV demux check sorted audio and video by DTS. The first packets at or after 183.25 and 186.25 s are 3.34 MiB apart. Other three-second spans need up to 10.11 MiB. Larger compressed read-ahead may help here, but can trade away decoded pictures. Keep 2 MiB in this release. Reproduce on a wired host with a timed short write pause, measure unread and buffered data in a separate diagnostic title, then compare with a larger reserve on identical packets before changing the default.

## 103  Repeat the controls and bracket the A/V reference

[Packaged controls and short checks](BETA2-CANDIDATE.md#controls-and-timing) include four opens, eight visible landings within one source frame, four pauses, four next-picture resumes, four Stops and return to idle. Relative to main, local Q3 cut 293, 217 and 231 ms at the three moderate seeks, within rounding. At 88% the extra reserve preserved all measured holds at essentially unchanged latency. HTTP still had six uneven holds on the 88% seek. Calibration repeated within 0.02 ms across independent standalone runs. Preserve the original movie clock. Record this as relative sync. Music, photo, catalog and service evidence has its own scope. Allow time for personal use before any release.

## 104  Preserve the network control for the next run

Extract the [passive server sampler](xodk/tests/playback/integration/beta2/README.md#interruptions) from the private experiment. Use relative monotonic timestamps for future captures. Keep the first movie receipt unchanged. Offline replay isolates exactly one 2.761 s open-window plateau in the selected samples. Windows loopback and controls for missing samples, closed windows, no retransmission, an empty flight and reversed order passed. The method cannot measure Xbox ring occupancy. This is test tooling only.

## 105  Install and return without replacing the dashboard

The [private qualification record](BETA2-CANDIDATE.md#installation-and-personal-use) pins the archive, clean XBE and two launch recordings. Stage a new app under E on the upgraded console. Require the original dashboard to be active, the destination absent and the portable profile free of credentials. Use private temporary names and verify before activating the executable. Before first boot a second full readback matched all 2,101 files. Boot the installed title directly, check the empty Play shelf, exit with direct S3, verify the active dashboard digest and the new local profile, then launch the Apps tile with A and Exit again. Both routes worked. No change to the source image after `24f10dd849`. Preserve the [personal use and overnight checklist](CODEX-HANDOFF.md). The dashboard remains the default. Release approval is outstanding.

### End-of-session verification

Stopped the temporary HTTP server. Two checks of the isolated lab title agreed on 2,916 entries. Removed only the inventoried lab tree, preserving the source films and recordings on the host. Read back the active dashboard and candidate executables again. Both still matched. The private portable profile retained its log and settings. Direct S3 dismissed the dashboard screensaver and the original Play shelves were visible. No other test was left running.
