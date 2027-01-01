# Finding the playback ceiling on an original Xbox

[January 1 release comparison](PLAYBACK-RELEASE.md) · [Earlier engineering report](PLAYBACK-MORNING.md)

Use the [video optimization ledger](VIDEO-OPTIMIZATION-LEDGER.md) to trace measured gains, rejected approaches and reproduction steps. The [playback journal](PLAYBACK-JOURNAL.md) records the order of experiments.

See [the later private Beta 2 checks](BETA2-CANDIDATE.md) for transfer recovery, calibration, revised seek timing and two LAN interruptions on Sintel. “Final” in the integration series refers to that specific build. Keep the two series separate.

## January 1, 2027 · Full movies and decoder limits

| Physical screen | Result | Decision |
| --- | --- | --- |
| Clean main to integrated Release, 720p30 Big Buck Bunny Q5 over wired HTTP | 18,646 → 19,037 distinct pictures. Worst hold 1,233.328 → 33.333 ms. Deep-mute hits 29 → 0 | [Full physical HDMI comparison](xodk/tests/playback/integration/results/README.md). The clean XBE carries no mixer counters. |
| Final clean XBE `34925daf`, full local Q3 and wired Q5 | All 19,037 labels with 19,035 exact interior holds on each route. No deep-mute hits. | [Sound calibration, local seek latency and FTP recovery remain open](PLAYBACK-RELEASE.md#before-publishing-a-release). |
| Same XBE, complete Sintel Q4 and Tears of Steel Q3 over HTTP | 15,482 and 12,590 identifiable holds followed 3:2. | Cropped 24 fps sources. Unmarked static frames cannot be scored individually. |
| Same XBE, 720p24 charts on disk and HTTP | AVC Baseline passed 20 s. AVC High sustained 21.90 and 21.54 visible fps in a minute. MPEG-2 Main missed cadence on both. | [Short controls](xodk/tests/playback/integration/results/README.md#companion-tests) constrain broader claims. |
| Full 720p30 MPEG-4 Part 2, Big Buck Bunny Q3 on disk | 659.918 → 634.568 seconds. 68 → 0 holds of at least 100 ms. All 19,037 picture IDs in both. | The measured combination fixed the late slowdown. |
| All nine MP4s from disk | 173,895 presentations, all intervals in phase, no missing mixer frames | Q3 passed for each title at its encoded dimensions. |
| Same nine files over direct wired HTTP on the original measured image | 173,895 presentations, five runs pass. Missing sound on Bunny Q3/Q4/Q5 and Sintel Q3 | Use the [film table and encoding command](BLURAY-ENCODING.md#full-movies-on-the-experimental-player). |
| Later [Q5 Bunny LAN replay](xodk/tests/playback/lan/combined/full/README.md) on `dc2881a7` | 64 ms missing sound to zero, five uneven holds to zero. All 19,037 pictures at 30 fps | One complete measured pass. Saturated for five seconds or more. |
| 720p24/25 native H.264 in RAM, Fast filtering | Best mean of each tested selector pair was 24.79/26.71 decoder fps. These two configurations accumulated as much as 3.749/1.718 s excess in difficult spans. | Still below sustainable speed, even before presentation and sound. |

Each of the 18 movie runs reached the end and returned to idle using regular-kernel XBE `f9ca3be1` with bounded measurement counters. This is 3 h 45 min 50 s of measured player time. The test covered 1280×720p30, 1280×546p24 and 1280×572p24 sources at Q3, Q4 and Q5, with AAC stereo. [All runs](xodk/tests/playback/movies/movies.csv) · [Peaks](xodk/tests/playback/movies/stress.csv) · [Cam Link observations](xodk/tests/playback/movies/excerpts.csv) · [Release gates](NON-FUNCTIONAL-REQUIREMENTS.md).

The independent [clean Release replay and seek checks](xodk/tests/playback/release/ordinary.md) used the same local Q3 Bunny file. Cam Link recovered all 19,037 labels with 19,035 fully observable interior intervals at two refreshes each. The measured replay agreed on every interior interval. Sound timing moved 17 ms across the clean movie. Absolute A/V delay still includes receiver bias. Four subsequent clean launches reached all eight seek targets. Three of four disk seeks took over a second. [Shorter preroll](xodk/tests/playback/labels/seek/README.md) accelerated the response but hurt pacing during recovery. Keep the safer default.

In [two matched 720p24 regular-kernel AVC pairs](xodk/tests/playback/charts/README.md), High delivered 1,440 pictures at 21.93 fps on disk and 21.78 over LAN. Constrained Baseline delivered all 480 in phase with stereo sound in its 20 s chart. The last [native 480p30 YouTube open](xodk/tests/playback/stream/status.md) required login. Earlier live throughput is historical.

The [three native H.264 RAM studies](xodk/tests/playback/spatial/physical.md) used the same directly obtained compressed packets per title across all three builds. A 720p25 source permits about 8,144 nominal clocks per 16×16 macroblock for **the whole application**. Even ideal selection of the fastest observed packet times among all 28 passes leaves an estimated deficit of 351 clocks per macroblock in the limiting window. At 24 fps the analogous deficit is 1,833. This gives the decoder ten full pictures of lead and charges nothing for other work. No playback mode can rely on that assumption. No experiment here establishes a hard limit for a different algorithm.

## December 31 baseline and earlier research

December 31, 2026. Omega experiment based on 80e2d0d74530298e44aca1d03d9455adbf3606fe plus the local YouTube, network and decoder work in this checkout. These results describe a 128 MiB console at the normal CPU clock and HDMI capture at 1280x720, 60 Hz. Previously published 720x480 display results use a different presentation budget. Resolution labels below refer to the encoded source.

## Unmarked Blu-ray scenes and 720p YouTube follow-up

The [29 movie runs](xodk/tests/playback/film/README.md) include a full local and LAN comparison of six unmarked 23.976 fps encodes. MPEG-4 Part 2 Q5 passed both transports for both films. The [Blu-ray guide](BLURAY-ENCODING.md) includes higher-quality scene-specific choices and the color metadata check. These cropped pictures have fewer macroblocks than a full 720p stream.

The [decoder sweep](xodk/tests/playback/film/STREAMS.md) improved the estimated rate over the opening 600 draws of a 25 fps YouTube stream from 21.10 to 22.89 fps on CPU-managed surfaces. One direct GPU trial reached 23.88 over the opening, but only 22.63 over 39.8 seconds. The separate offset-plus-direct test froze and is excluded. On the CPU candidate the 24 fps stream improved from 19.35 to 21.14 over its first 600 draws. Neither is sustainable at its source rate. The repeat 480p30 Fast trial reached 29.97 draws/s over 88.8 seconds with no observed late or overflow drops or audio starvation.

## What changed

The normal XODK MPEG-2 path now asks the decoder to stream completed macroblock rows straight into display storage. Prediction still uses private references. Four display slots plus one reorder slot replace the extra whole-picture transfer when stride and available memory allow. The callback excludes the displayed slot, queued slots and the delayed reference. The previous copy path remains available under memory pressure or without matching widths. NXDK keeps its four active slots.

The [opt-in experiments](xodk/tests/playback/README.md) preserve the other useful results. They do not change the YouTube default. A developer can reproduce the [Pentium III kernels](xodk/player/pentium3-trial/README.md), event-driven fullscreen, timed presentation, LAN buffering and diagnostic builds separately from an ordinary release. Do not enable the entire experiment on stock 64 MiB hardware.

## Matched measurements

Each row is a separate real-console run. Normal kernel except where labeled OXOS. The counters below cover playback after prebuffer through the final checkpoint before stop or seek. Decoder counts can lead display because audio and pictures are buffered. Late discards, queue overflow, the MPEG worker's skipped uploads and pictures coalesced by the GUI are different. A media clock at 1.0x can hide missing pictures.

| Source and mode | Starting build | Historical FFmpeg kernels | With fullscreen wait | With timed queue and prefetch |
|---|---:|---:|---:|---:|
| 854x480p30 fast, fps | 26.30 | 28.83 | 29.68 | 29.98 |
| Media clock | 0.905x | 0.981x | 0.999x | 1.000x |
| Audio queue empty transitions | 126 | 21 | 0 | 0 |
| 1280x720p25 fast, fps | 17.02 | 18.80 | 20.17 | 21.05 |
| Media clock | 0.684x | 0.757x | 0.810x | 0.842x |
| Audio queue empty transitions | 314 | 270 | 231 | 209 |

The first three columns cover about 24.5 s each. The final 480p window is 59.508 s. Its 24.353 s checkpoint was 730 presents, 24.341 s media. The FPS figures count distinct successful picture handoffs. YouTube does not carry the test chart's IDs. HDMI recordings of ordinary content can confirm playback and stalls but cannot prove every original picture survived. Fast uses FFmpeg FAST and disables in-loop deblocking. It never requests frame skipping. Adaptive and non-reference discard are excluded. On the same direct-texture experimental executable the 480p30 normal run reached 25.15 fps, 0.843x and 207 audio gaps. Fast reached 29.90 fps, 0.999x and zero gaps over 29.3 s. Neither uses direct decoder surfaces at 480p.

The 720p25 direct texture run used 756 direct, zero copied pictures in 34.786 seconds. It reached 21.73 fps, 0.876x, six late discards and 223 audio gaps. The 720p24 animation delivered 839 pictures in 45.111 seconds, or 18.60 fps, 0.777x and 343 gaps. The opening scenes differ and the direct variant also enables inline CABAC and changed prefetch. Do not assign its entire gain to NV2A. No 720p YouTube run qualifies.

| 1280x720 local file | Before | Candidate | Candidate CPU | Minimum free | Audio gaps |
|---|---:|---:|---:|---:|---:|
| H.264 High, 24 fps | 14.98 fps at 0.649x | 18.27 fps at 0.774x | 98.7% | 32.3 MiB | 421 |
| H.264 Baseline fastdecode | 480/480 at 24 | 600/600 at 30 | 90.3% | 34.7 MiB | 0 |
| MPEG-4 Part 2 | 480/480 at 24 | 600/600 at 30 | 71.6% | 30.2 MiB | 0 |
| MPEG-2, 24 fps | 425/480 | 480/480 | 91.5% | 43.7 MiB | 0 |

These are 20 s moving synthetic files. The two 24 to 30 comparisons are higher-rate stress tests. No baseline speedup is inferred from different input rates. High was stopped during the old run and reached EOF in the new run. The MPEG-2 control used 96.9% CPU, 48.5 MiB minimum free and zero gaps despite missing 55 pictures. MPEG-2 at 30 fps with a deeper queue and merged prediction runs delivered only 441/600.

See the [full counter table and XBE hashes](xodk/tests/playback/benchmarks.csv), [clean release observations](xodk/tests/playback/release.csv), [Cam Link picture audit](xodk/tests/playback/captures.csv), [fixture hashes](xodk/tests/playback/fixtures.csv) and [profile identities](xodk/tests/playback/profiles.csv). L and N denote local storage and passive HTTP on the wired LAN. b, h, p and m select Baseline, High, Part 2 and MPEG-2. Y identifies native [30 fps](https://www.youtube.com/watch?v=oE93J33SfHY), [25 fps](https://www.youtube.com/watch?v=IAkj32VPcUE) or [24 fps](https://www.youtube.com/watch?v=YE7VzlLtp-4) streams. The last title is Big Buck Bunny, Blender Foundation, [CC BY 3.0](https://peach.blender.org/about/). No Invidious, video proxy or external transcoder was involved.

## Clean release and independent overhead check

The 124.798-second 480p30 timed-queue run reached 3,719 presentations but saw 40 empty-audio transitions as difficult passages consumed its reserve. The app imposed a one-second audio ceiling. The larger reserve test allowed 64 pictures when at least 52 MiB was free on an upgraded machine, started at 1.8 s and targeted 1.9 s queued audio, with a two-second safety limit. The matching 124.104 s diagnostic run delivered 3,719 presentations at 29.967 fps and 0.99977x with zero late discards, queue overflows or observed underruns. Minimum free RAM fell from 37.07 to 17.52 MiB. CPU was 98.1%. This trades startup, seek latency and about 20 MiB of headroom for continuity.

The clean uRelease executable combined that reserve, the timed queue and MPEG pacing. Its SHA-256 was 1a00ad4a0ee2561e88d51ab58fa825f086bdd22ced2053f524db93c1e15c1fba. The two extra log strings were absent and no test rows were appended. Its default-kernel replay of 480p30 showed 124.331 s of media after 125.947 s from command acknowledgement, including startup and the final read. The instrumented companion run reported 124.075 in 125.668 s. The two differences between wall and media were 1.616 and 1.593 seconds. There is no resolved logging penalty in this pair. Production logging and normal timekeeping remained active. The acknowledgement itself took 1.509 and 1.603 s respectively. These are not first-picture times. Six seconds after the clean seek command, the player was at 95.596 s. The recording was silent and contained 7,559 capture samples with a 33.33 ms maximum gap. Per-source counters cannot be recovered from that ordinary YouTube video.

The clean normal-filter 480p25 run gave 40.264 s in a 40.402 s window. The clean fast 720p25 and 720p24 runs respectively reached 22.403 s in 27.143 s and 21.922 s in 26.038 s. All four used separate audio and video streams and the same physical 720p display mode.

The table compares the same files in counter and clean builds. Each interval runs from first to last source ID, excluding startup and the last picture's hold. The delta in ms is clean minus instrumented. Negative values measure a shorter span. Different initial phases, scheduling and buffering easily shift these numbers by a few refreshes. The matched variants share the active playback path but the final executable also includes changes for other formats. A dash means no matching diagnostic pass at that duration.

| 720p source, fps, route | Counter build IDs | Clean IDs | Clean span (s) | Delta (ms) | Clean p95 / max hold (ms) |
|---|---:|---:|---:|---:|---:|
| H.264 Baseline, 30, HTTP | 1800/1800 | 1800/1800 | 59.9167 | -17 | 50.0 / 83.33 |
| H.264 Baseline, 30, disk | - | 1800/1800 | 59.9167 | - | 50.0 / 116.67 |
| MPEG-4 Part 2, 30, HTTP | 1800/1800 | 1800/1800 | 59.85 | -33 | 50.0 / 150.0 |
| MPEG-4 Part 2, 30, disk | - | 1800/1800 | 59.95 | - | 66.67 / 116.67 |
| MPEG-2, 24, HTTP | 1440/1440 | 1440/1440 | 59.8833 | -50 | 66.67 / 83.33 |
| MPEG-2, 24, disk | 1440/1440 | 1440/1440 | 59.9333 | +0 | 66.67 / 83.33 |
| MPEG-2, 25, HTTP, no B | 1500/1500 | 1500/1500 | 59.8833 | -17 | 50.0 / 66.67 |
| MPEG-2, 25, disk, no B | - | 1500/1500 | 59.95 | - | 50.0 / 83.33 |

The clean recording and its XBE identity can be matched by filename in [release.csv](xodk/tests/playback/release.csv) and [recordings.csv](xodk/tests/playback/recordings.csv). Each one-minute clean movie capture contains 3,841 encoded samples with maximum timestamp intervals of 16.667 ms. FFmpeg decoded every sample before the frame-ID check. All eight disk and LAN charts appeared in order with no missing or reversed IDs. Normal 60 Hz cadence repeats a 30 fps picture for about 33 ms. The longer holds in the table matter even at full throughput.

A further control recording used direct S3 input to pause, resume and stop the local Part 2 movie. The player remained at 5.120 seconds while paused and then advanced. The source counter stayed on frame 153 for 318 capture samples and resumed at 154. A 55% seek by RPC jumped from 248 to exactly 990. The controller then stopped playback and the app returned to idle.

The same XBE was read back for identity before each test series. The counter build used the same historical objects as the clean build for the matching active paths. The event-only and timed-queue variants remain separate so regression tests can distinguish launch, seek and throughput. OXOS scheduling overhead, diagnostic logging, player counters and camera cadence are separate effects.


A further clean build (uSmooth) increased the movie queue's presentation horizon from 50 ms to the lesser of 250 ms and remaining queued audio. It allowed nine immediately accessible pictures in place of five when covered. In one matched LAN Part 2 repeat the longest HDMI hold fell from 150 to 83 ms. The H.264 Baseline maximum remained 83 ms. Both still showed 1,800/1,800 with p95 holds of 50 ms. This is a promising single-run tail result. It does not imply a uniform 33.3 ms cadence or a measured reduction in CPU. The extra patch remains opt-in pending repeated trials with audio sync and stalled reads.

## Network, seeks and the display

The first HTTP Baseline 24 run lost four pictures. A 512 KiB ring got all 480 on the repeat but lost two in a minute. On the Part 2 30 fps chart that ring delivered 1,726/1,800, with losses every 2 to 3 seconds despite 78.2% CPU and no empty audio queues. Waiting for a 32 KiB read after one fragment also proved unsafe for a slow sender. The revised worker publishes short reads, has a 2 MiB buffer and runs only on eligible private IPv4 movie requests. The timed queue puts up to five decoded pictures within reach of the GUI thread and bounds waits to 12 ms. Audio is still the clock. It releases queued references on seeks. The change from 1,726 to 1,800 cannot be attributed to RAM alone.

The 720p30 Baseline and Part 2 timed builds delivered all 1,800 HDMI frame IDs in order on each one-minute LAN run. CPU was 95.96% and 82.82% respectively. Minimum observed free RAM was 30.23 and 30.96 MiB. Both recorded zero queue overflows and zero audio gaps. These are not perfectly even 33 ms intervals. The 95th percentile hold was 50 ms for each, with occasional 83 ms and 117 ms holds in the encoded captures. The older Part 2 ring had a maximum 283 ms hold. Capture cadence, clock phase and presentation jitter can all contribute.

For the intentional seek the 30 fps chart jumped from ID 281 to 990 at capture frame 690, exactly 33.0 s or 55% of the minute. The interval from the last old picture to the first new one was about 633 ms. The status clock reached 38.461 s six seconds after the command. On direct YouTube the 95 s seek reached 96.726 s at the first six-second follow-up. These are separate measures of landing accuracy and responsiveness. The timed-queue xemu build also passed pause, resume, seek and stop on each local codec and direct 480p30, plus return to the menu. Emulator timing was excluded.

HTTP server records distinguish a short content probe, a tail request, a seek and a completed transfer. Closing a probe early is expected. A dropped picture with the audio clock advancing is not proof that Ethernet disconnected. The earlier [receive-pressure investigation](YOUTUBE-RESOLUTION-TRIALS.md#network-retest-on-hardware) remains relevant. Native YouTube uses its own separate audio and video ranges over one transfer at a time. The private LAN worker does not intercept YouTube TLS, and these HTTP results do not cover SMB. No SDK receive buffer tuning or changed link speed was needed.

### Testing above the target

With the timed MPEG-2 presenter the same one-minute, 24 fps, two-B-picture file delivered 1,440/1,440 visible IDs locally and on LAN. Measured CPU went from 89.40% to 94.44%, free memory from 37.54 to 36.52 MiB minimum, with no queue-empty transitions. An earlier LAN run of that same file with the small ring had 1,421/1,440 and one gap. The 25 fps no-B file reached 1,500/1,500 on LAN, 93.54% CPU and 36.45 MiB free. This is a second operating point, not a controlled B-frame A/B because the rate changed too. The 30 fps two-B file presented only 436/600 under the new timing policy. There is still a hard compute constraint.

Part 2 at 36 fps showed 720/720 in 20.040 s, but audio ran dry ten times. At 40 fps only 799/800 appeared in 21.363 s, with one overflow and 83 audio gaps. Neither qualified. The 40 fps run illustrates the cost of accepting an almost complete picture count without checking speed.

The 480p25 normal YouTube sample needed only 76.3% CPU, with 51.83 MiB minimum free, 748 presentations in 29.933 s, no drops and no empty audio queues. Its 720p25 variant was CPU-bound. The 720p24 animation with the timed queue still delivered only 18.81 fps and 0.784x, with 240 gaps through 35.027 s. No evidence supports automatic selection of native 720p on arbitrary YouTube videos.

## Practical encoding choices

Match the film's frame rate. Keep progressive square pixels, 8-bit 4:2:0 and two-channel audio. The test GOP was one second. For movies, start with the native 23.976/24 or 25 fps cadence and validate difficult cuts and grain. Our generated sources were integer-rate. The following settings are starting points, not guarantees. They describe preparing a library file once, never a requirement for an on-demand transcoding service.

* H.264 in MP4 with AAC stereo, 48 kHz at 128 kb/s. Use Constrained Baseline, CAVLC, one reference, no B pictures, fastdecode, veryfast and CRF 21. This avoids requiring playback to disable a filter that the file expects. The coding tools can reduce compression efficiency. CRF does not cap peak bitrate. Test difficult scenes before batching. Ordinary High with CABAC and B pictures failed even at 24 fps.
* MPEG-4 Part 2 in MP4 with the same AAC settings. Use the native mpeg4 encoder at q:v 5 without B pictures, GMC or quarter-pixel motion. This had the best measured CPU headroom among the 30 fps trials. It generally costs more space.
* MPEG-2 program stream with MP2 stereo, 48 kHz at 128 kb/s. Use progressive video at q:v 5, with no B pictures for 25 fps. Two B pictures worked on the 24 fps test. Avoid 30 fps for this workload.

For a known 1280x720p24 source, reproduce the key settings with these FFmpeg arguments. Use a new output path and retain the source.

~~~sh
ffmpeg -n -i input.mkv -map 0:v:0 -map 0:a:0 -pix_fmt yuv420p -c:v libx264 -profile:v baseline -preset veryfast -tune fastdecode -refs 1 -bf 0 -crf 21 -g 24 -c:a aac -ar 48000 -ac 2 -b:a 128k -movflags +faststart baseline.mp4
ffmpeg -n -i input.mkv -map 0:v:0 -map 0:a:0 -pix_fmt yuv420p -c:v mpeg4 -bf 0 -q:v 5 -g 24 -c:a aac -ar 48000 -ac 2 -b:a 128k -movflags +faststart part2.mp4
ffmpeg -n -i input.mkv -map 0:v:0 -map 0:a:0 -pix_fmt yuv420p -c:v mpeg2video -bf 0 -q:v 5 -g 24 -c:a mp2 -ar 48000 -ac 2 -b:a 128k -f mpeg movie.mpg
~~~

## Scope of acceptance

The synthetic series used local fixtures and direct YouTube playback. The separate Blu-ray series used supplied movie scenes. No network service produced new media on request. Source format, CPU, RAM and queue counters came from separate diagnostic passes. The release had no profiler, resolution log or stream trace and used the regular kernel. A test-only choice of representation and decode mode was exposed, so this is a clean experimental Release XBE, not an assertion about the default Watch UI. After that series, the installed dashboard was restored, its executable hash was unchanged and Cam Link confirmed its return. The ordinary 240p selection and normal profile were not replaced.

The Windows companion recorded silent Cam Link AVC at 1280x720. The capture timeline was decoded separately. Every ID means every labeled source picture appeared at least once in the encoded recording. It says nothing about precise sub-frame scanout, physical audio fidelity or perfect pacing. Underruns count occasions on which a running player saw the audio queue empty before EOF. They are neither counts of missing audio samples nor a recording of what the listener heard. RAM is the minimum sampled free physical memory in the diagnostic window. RPC and FTP were used at boundaries, without continuous MCP polling.

The separate 128 MiB xemu overlay verified the timed-queue XBE (SHA-256 e14f60c44c539169ff5b38148051961ef36188b95f1988f9bd965dc0afa54d9f). The direct 480p30 seek passed 95 seconds. Local 720p24 High, Part 2 and MPEG-2 passed pause, resume, seek and stop. Menu navigation worked after playback. The emulator-only entropy adapter was absent from physical builds.

## Measurements that changed the design

At 733.33 MHz, the budget is about 24.44 million CPU cycles at 30 fps, 29.33 million at 25 and 30.56 million at 24. A 720p frame has 3,600 macroblocks. Even allowing the entire processor to video gives only about 8,148 cycles per macroblock at 25 fps. One 8-bit 4:2:0 plane set is 1,382,400 bytes. A full extra copy at 25 fps causes about 69 MB/s of reads plus writes before counting cache effects. That is only one traffic source.

The historical-kernel decode-only executable removed audio decode and GPU presentation but kept network, demux, scheduling and video decode. It produced 524 frames in 15.057 s at 480p and 462 in 20.084 s at 720p. The first had 4.6 ms per picture left for the rest of the 30 fps pipeline. The second needed 43.47 ms per picture before audio or transfer against a 40 ms budget. This is a measured bound for this software and clip. It is not a theoretical silicon limit. Later prefetch and CABAC variants differ.

For 720p25 the direct run still needs 15% more delivered pictures per second to hit 25. Eliminating all remaining upload work is unlikely to supply that. The 24 fps animation needs 29% more. Faster Baseline local playback rules out a universal 720p pixel limit. Reference traffic, residuals, motion, entropy coding, B pictures and deblocking matter.

### Profiling costs and hot spots

The same event build used XODK 0.1.16-BETA with temporary OXOS 0.6.11-BETA. Three nine-second 500 Hz CPU samples used its unstripped symbols. The 480p30 run on the regular kernel gave 29.68 fps. On OXOS with sampling disabled it reached 28.50. With sampling enabled for part of the run it reached 27.43 and the media clock fell from 0.998x to 0.946x. These single-run differences of about 4% and 3.8% include run variance. Do not use them as universal correction factors. Sampled MPEG-2 presented only 423 of 480 versus 480 on the regular kernel.

| OXOS CPU self time | Leading functions |
|---|---|
| 480p30 H.264 | memcpy 12.5%, CABAC macroblocks 9.4%, MMX chroma 5.7%, horizontal qpel 5.2%, filling caches 4.8% |
| 720p25 H.264 | memcpy 12.1%, CABAC macroblocks 8.6%, horizontal qpel 5.8%, filling caches 5.4%, weighted biprediction 4.8% |
| 720p24 MPEG-2 | memcpy 22.9%, full-pixel column prediction 15.6%, MPEG-2 block decode 11.6%, streaming rows 7.0% |

memcpy includes multiple callers. Even treating all 12.1% as removable would imply a roughly 1.14x upper bound for that one profiled workload. The actual ceiling for removing one copy is lower. The SDK already uses aligned string operations. Replacing all memcpy calls without call-site measurements is a poor bet.

### What we tried and what to avoid

* [FFmpeg removed MMX paths](https://github.com/FFmpeg/FFmpeg/commit/4011a76494a5ff6844312813bc753aae8e54c2f0) as the supported x86 baseline moved. Restoring selected [n4.4 routines](https://github.com/FFmpeg/FFmpeg/tree/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1/libavcodec/x86) under private symbols in the n9.1 decoder avoids reintroducing the old parser and demuxer. The 32-bit test exercised 131,072 comparisons of prediction and DSP blocks, with MMX state cleanup. A kernel test does not prove whole-movie equivalence. Preloading 32-byte cache lines and enabling x86 CABAC in one translation unit are experimental. The [recipe](xodk/player/pentium3-trial/README.md) retains hashes, original licenses, ISC macro attribution and LGPL source requirements. No proprietary libraries were added.
* The original [XBMC fullscreen loop](https://github.com/svn2github/xbmc4xbox/commit/59919f4af4b6c6a96c54f07367d301969fc4ed20) and [Redux application](https://github.com/antonic901/xbmc4xbox-redux/blob/8d587df1f0df297c991e298893198197a4cf5c1e/xbmc/application/Application.cpp#L684-L695) informed the event experiment. GL ownership stays on the GUI thread. Deadlines expire quickly for input, dialogs, pause and seek. A three-picture queue that rendered every tick regressed 480p30 to 29.18 fps, 0.974x and 59 audio gaps. Increasing audio and frame queues alone still lost pictures. Extra RAM absorbs brief bursts and cannot fix a long-term deficit.
* MPEG-2 uses the existing [XODK provider interface](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/media/video/video_decoder.h). Byte comparisons against ordinary decoder output included B-frame reordering, interlaced material, resynchronization and guard regions. The trial that redirected MPEG program streams through the current FFmpeg configuration failed at open. It yielded no valid speed measurement. Coalescing predicted macroblock spans did not establish a separate speedup.
* [NV2A](https://xboxdevwiki.net/NV2A) is an NV20 relative. [PC XvMC support](https://download.nvidia.com/XFree86/Linux-x86/100.14.06/README/appendix-g.html) does not establish an Xbox block decoder or an H.264 integer transform. Prior [physical chroma trials](YOUTUBE-RESOLUTION-TRIALS.md#can-nv2a-do-chroma-motion-compensation) missed exact rounding and required roughly 50 ms of immediate submission plus 520 ms of synchronous readback against 2.55 ms for the hot CPU comparison. In-loop H.264 references need exact samples visible to later predictions. No reliable IDCT or motion acceleration route was demonstrated. Direct planar sampling is useful for presentation but depends on private GL state, contiguous pages and synchronization. It remains experimental.
* [Redux removed MPlayer](https://github.com/antonic901/xbmc4xbox-redux/pull/235). Historical low-resource choices such as skipping the loop filter, [FourthTube non-reference discard](https://github.com/erievs/FourthTube/commit/224e41e0803e8e568ba76914faedc9f034c26f1f) and [Sunshine's Xbox presentation work](https://github.com/SunshineStream/Sunshine-client/pull/340) informed controls. The 3DS has a different media engine. No discarded-picture path qualifies as full speed. AVC 8-bit 4:2:0 with AAC remains the direct stream under test. For a 30 fps source, prefer a lower AVC representation when full filtering or difficult motion exceeds the budget. An upscaled output is not native 720p.
* Redux 4.0.0-stable (0f28f13d7d) opened the same High, Part 2 and MPEG-2 720p24 files in an isolated xemu guest using its portable profile. At about 5/11/17 s the visible IDs were 108/251/395, 126/269/414 and 112/255/399. All returned Home. This is a compatibility control only. Its [startup code](https://github.com/antonic901/xbmc4xbox-redux/blob/0f28f13d7d0414f38ff5b173f442b31de9d9511d/xbmc/Application.cpp#L5857-L5879) clears shared scratch storage. The installed physical dashboard and Xodi data were left alone.
* Reviewed existing [XODK #11](https://github.com/kooscode/xodk/issues/11) and [#12](https://github.com/kooscode/xodk/issues/12) and [NXDK #774](https://github.com/XboxDev/nxdk/pull/774), [#722](https://github.com/XboxDev/nxdk/pull/722) and [#741](https://github.com/XboxDev/nxdk/pull/741) against the earlier tracker notes. The measured changes here are decoder selection and application scheduling, or use capability already in XODK. They establish no new SDK defect. There is no new upstream candidate or public patch.

## Follow-up on native 720p

[Frame-level measurements, release checks and historical research](xodk/tests/playback/p3/README.md) now separate CPU decoding, texture uploads, the sampler and direct NV2A access. A three-set fence experiment reached source cadence over the opening of one 720p25 stream. Harder scenes still fell behind, even with in-loop filtering disabled. Treat the following list as the priorities at the time of the earlier measurements.

## What to try next

The leading opportunities are exact weighted biprediction and CABAC, reference-frame layout and avoiding redundant copies by caller. A further NV2A experiment should first demonstrate exact integer results for all boundary cases in a batch with no CPU readback per block. For playback acceptance use longer real films with cuts, grain, subtitles and seeks and a range of YouTube titles. Keep presentation IDs and decoded audio continuity independent from source metadata, dashboard refresh and wall clock. This test set cannot certify an entire library or a film-length session.
