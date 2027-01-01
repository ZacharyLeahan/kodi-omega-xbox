# XODK playback integration review · January 1, 2027

**Update.** The [private Beta 2 qualification report](BETA2-CANDIDATE.md) supersedes the status below for the candidate only. The earlier main image remains the comparison control. Driver protection, faster local seeking and the new A/V reference are covered there. HTTP interruptions and personal testing still affect sign-off.

**Source integration verified. Binary release qualification remains open.** The ordinary Release played every numbered picture in a complete 720p30 movie over wired HTTP. A network outage after bulk FTP, slow local seeks, uncalibrated audio timing and long-session reliability still need work. This result applies to the source build on the 128 MiB console. Beta 1 predates it.

## One file, two builds

The 733 MHz physical Xbox decoded the same 383,328,970-byte *Big Buck Bunny* Sunflower MPEG-4 Part 2 Q5 file with real 48 kHz stereo AAC. The private server sent the original bytes. The Xbox ran the regular kernel at 1280×720p60 with profiling disabled. The Windows companion recorded Cam Link HDMI and its stereo input. We used direct S3 for physical control and kept telemetry polling off during playback.

| Complete Q5 over wired HTTP | Main `5da0f88d57` | Candidate `9b89aaaaae` |
|---|---:|---:|
| Unique labels / 19,037 | 18,646 | **19,037** |
| Visible fps / playback speed | 28.1349 / 0.957499× | **30.0001 / 1.000004×** |
| Correctly timed consecutive interior transitions | 8,283 / 18,644 | **19,035 / 19,035** |
| Interval median / p95 / p99 / worst, ms | 33.333 / 50 / 66.666 / 1,233.328 | 33.333 / 33.333 / 33.333 / 33.333 |
| Holds of at least 100 ms | 67 | 0 |
| Deep-mute detections / comparable active windows | 29 / 93,408 | 0 / 112,962 |

The [HDMI results](xodk/tests/playback/integration/results/README.md) exclude incomplete boundary holds. Nine two-refresh holds on main skipped a label. At the 22.51 Mb/s peak, 30 transitions took 68 refreshes on main and 60 on both clean candidates. The first build and the final renderer-timeout build independently completed Q5. Review the [build digests](xodk/tests/playback/integration/results/builds.json), [media and recording digests](xodk/tests/playback/integration/results/films.csv) and [analysis procedure](xodk/tests/playback/integration/README.md).

HDMI audio windows overlap. Silence, uncertain matches and intervals outside the source are excluded. Final Q5 matched 1,241 of 1,269 waveform windows. Picture lead measured 44.86 ms median, 51.81 ms p95 and 59.17 ms maximum. Sound progress changed by +15.88 ms against the receiver clock. The clean title has no mixer or CPU probes. The [earlier measured build](xodk/tests/playback/lan/combined/full/README.md) reported zero missing frames in 30,438,400 monitored stereo frames, no APU drops or underruns, 69.43% CPU busy and 25.62 MiB minimum sampled free. The final Q5 run had 61.32 and 61.75 MiB available at the two idle checks.

## Which files to use

Use [these commands](BLURAY-ENCODING.md) and the [reference sources and credits](OPEN-MOVIES.md). All rows below used the same candidate with HD output except the additional SD check. Keep the source frame rate. Use progressive MPEG-4 Part 2, no B frames, a one-second GOP, 4:2:0 video and stereo AAC-LC in fast-start MP4 for these films.

| Source and transport | Physical observation and limit |
|---|---|
| Bunny 1280×720p30, disk Q3 | All 19,037 labels and 19,035 exact holds, even after network loss. No deep mutes in 112,766 active windows. Use Q5 for wired HTTP. |
| Sintel Blu-ray 1280×546p24 Q4, wired HTTP | Complete short with English downmix. 15,482 of 15,482 measurable holds had correct length. |
| Tears of Steel 1280×572p24 Q3, wired HTTP | Complete short. 12,590 of 12,590 measurable holds had correct length. Both scope films alternated 3:2 across all linked pairs and had no detected deep mutes. Static pictures limit identification. |
| AVC Constrained Baseline 1280×720p24, disk and HTTP | All 480 pictures and 478 phased holds in a 20-second chart. Film endurance remains open. |
| AVC High 1280×720p24, disk and HTTP | All 1,440 chart pictures in each run, but only 21.90 and 21.54 visible fps, with audio dips. Fails. |
| MPEG-2 Main 1280×720p24, disk and HTTP | All 480 chart pictures. Only 439 and 443 of 478 holds had normal length. Fails the 95% gate. |
| 720×404p30 local MP4 | All 600 labels and 598 exact holds on HD and the separate default 720×480 build. |
| Native YouTube | Both main and candidate showed two saved subscriptions. Anonymous search and default 240p play failed before streaming on both. The console clock appeared stale. The cause remains open. |

## What the Release build enables

* [Single-configuration XODK Release with FFmpeg](README.md#xodk-application) generates 14 verified objects. The n9.1 parser remains in place. Selected n4.4-derived MMX, MMXEXT and SSE1 functions support 8-bit AVC. The Part 2 path uses bounded signed coefficient decoding. The player includes MPEG-2 row processing and picture ordering.
* Bounded reads, asynchronous local disk buffering, absolute presentation timing and three fenced NV2A YUV surface sets reduce stalls and copies. A copy path remains for unsuitable buffers. The 20 MiB DMA budget and title memory checks matter on shared RAM.
* The 2 MiB HTTP reader targets private numeric IPv4 and lowercase `.mp4` or `.mpg` on machines reporting ≥96 MiB total, with >8 MiB free and ≥128 KiB remaining when starting the worker. The 4 MiB asynchronous disk reader checks the title budget separately (≥96 MiB), plus >40 MiB free, a local file ≥8 MiB and an initial position of zero. The pinned lwIP checksum object is application-local. The optimized build requires the pinned XODK library. If only the lwIP source checks fail, the SDK checksum stays in use. Other SDK archives require opting out of optimized playback. Stock 64 MiB compatibility remains unverified.
* `-DKODI_XODK_OPTIMIZED_PLAYBACK=OFF` selects the conventional path. Both modes keep a consistent HTTP object layout and serialized YouTube ranges up to 192 KiB. HD output requires `-DKODI_XBOX_HD_MENUS=ON`. The [renderer test](xodk/tests/playback/integration/test_handoff.py) checks 15 simulated cases, including a four-second limit on a due handoff without progress.

The tested HD XBE has SHA-256 prefix `34925daf`. A clean build using the same Git revision and timestamp reproduced its bytes. The unstripped PE differed. Later commits added documentation and offline checks. Revision metadata changes the XBE, so verify any release tag again. No experimental selector, temporary clock, OXOS sampler, diagnostic counters or manual relink was required.

## Before publishing a release

1. Reproduce the [loss of FTP and HTTP control](xodk/tests/playback/integration/results/README.md#final-local-playback-during-network-loss) on a separate transfer-only control and candidate. It followed a verified 608 MB transfer and readback before local playback. The UI and disk playback stayed responsive. Relaunch restored network access. SDK ownership is open.
2. Reduce seek latency. Two extra opens per route passed pause, resume and Stop. All eight seeks progressed within 28 ms of target. Disk took 776–1,249 ms, with three over one second. Wired HTTP took 921–1,353 ms. First picture took 784–830 ms on disk and 951–982 ms on LAN.
3. Calibrate HDMI sound against a simultaneous marker and verify the [50 ms gate](NON-FUNCTIONAL-REQUIREMENTS.md). Q3 apparent lead was 55.20 ms median and 61.42 ms p95. Run a continuous 90–120 minute single-file test from cleared sources, including tail drain, repeated opens and resource recovery. No eligible feature-length file was available for this pass.
4. Retest native service access with independently verified time. Keep full-height AVC High, sustained 720p YouTube and physical 64 MiB qualification out of this claim.

The scratch installation was removed after checking ownership. The installed dashboard matched its original hash and responded to direct input. No firmware, installed settings or clock changes were required.

## Freeze and test the package

Use [milestone 1 in issue 117](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/117) to track sign-off. The source integration and the downloadable package have different acceptance dates. The figures above belong to the specified XBE.

| Step | Evidence to keep before moving on |
|---|---|
| Prepare a private candidate | Build from a clean checkout of the chosen main commit. Use an empty staging directory because incremental asset copies can leave removed files behind. Record SDK, compiler, FFmpeg inputs, display settings, revision and `SOURCE_DATE_EPOCH`. Verify the packaged code. |
| Inspect the ZIP | Include `KodiOmega/default.xbe`, required assets, licenses and a clean `portable_data/README.txt` marker. Exclude real profiles, secrets, debug files, lab inputs and recordings. Keep corresponding sources and relinking materials. Hash the XBE, ZIP and per-file manifest. Extract into a new location and compare every path and hash. Retain the previous working app and profile as rollback. |
| Test the extracted package | Launch in a separate writable app directory with the normal dashboard untouched. Verify profile isolation, cold launches, SD and HD, subtitles, pause, visible seeks, resume, Stop, repeat opens and dashboard return. Repeat the complete local Q3 and wired Q5 trials, both 24 fps movies and the cleared endurance test using [the physical procedure](xodk/tests/playback/integration/README.md). Collect internal counters in a separate diagnostic build. |
| Use it daily | For several days exercise games, Insignia, movies, library updates, music, photos, networking and MCP. Record each exception with candidate hash, settings, reproduction steps and recovery. After a fix, issue a new candidate and repeat the affected checks. |
| Freeze and compare | Keep the accepted package unchanged. Prepare opt-in diagnostics separately, map the counters to Redux and quantify overlay overhead. Use clean HDMI for the matched 36-playback comparison. Record unsupported cases, ties and losses. |
| Publish after approval | Review remaining exceptions and comparison results, then approve the exact ZIP, hashes, tested hardware, installation and rollback steps, credits and release notes. Tag the tested revision. Keep future SDK contributions on their own schedule. |

## Provenance

See the [AI disclosure](../README.md) and [sister projects](../README.md#project-credits), [FFmpeg, x264 and XODK notices](xodk/player/codecs/README.md#attribution), [film credits](xodk/tests/playback/movies/CREDITS.txt), [historical sources and rejected approaches](VIDEO-OPTIMIZATION-LEDGER.md) and [chronological journal](PLAYBACK-JOURNAL.md). Keep the source, patches, applicable notices and relinking materials with any later binary distribution. The experiments and raw media are separate from the packaged player.
