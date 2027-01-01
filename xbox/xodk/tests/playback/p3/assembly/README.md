# What moved 720p playback on a Pentium III Xbox

On the physical 128 MiB console, the three-plane copy saved **0.53 ms per packet** on the 25 fps YouTube prefix and **0.60 ms** on the 24 fps prefix. Fixed-offset prefetch saved **0.20 ms** at 25 fps. These are separate measurements. Their gains cannot be added. The first live three-plane recording still fell short of the source frame rate.

The two sources are [Inside the CPU](https://www.youtube.com/watch?v=IAkj32VPcUE) and [Big Buck Bunny](https://www.youtube.com/watch?v=YE7VzlLtp-4). Omega fetched 1280x720 AVC directly. No intermediate video service or transcoder was used. All YouTube measurements below use the experimental Fast setting, which turns off in-loop deblocking and enables FFmpeg's fast flag. No deliberate frame skipping or adaptive decoding. Ordinary filtered playback is a harder target. The 1280x720 output mode and the 1280x720 bitstream were checked separately.

## Playback through the whole application

The first recordings used the regular Xbox kernel, a static Release XBE per build, the [three-set direct surface ring](../README.md), and 1408/704-byte pitches. OXOS was absent. No packet trace, timed loop counters, checksum or continuous MCP sampling. The test interface selects the source and Fast mode, and a one-shot clock correction at application startup restores valid HTTPS time after boot. There was one status and free-memory measurement at the end of each run.

| 25 fps source IDs | Control | Three planes | Pictures identified in each |
|---|---:|---:|---:|
| 120 through 548 | 25.029 fps | 25.029 fps | 429 / 429 |
| 648 through 1216 | 21.340 fps | 21.707 fps | 569 / 569 |

The hard interval took 26.617 and 26.167 seconds respectively, against 22.720 seconds of source time. This is one pair and a provisional gain of 1.72%. The Cam Link recorder warned of input drops on the three-plane run. Saved timestamps alone cannot rule out missing input. All 569 source pictures were identifiable in that interval. The opening from frame zero contains ambiguous pictures and is excluded. The [camera summary](camera.csv) and [ambiguous windows](ambiguous.csv) include onset counts and SHA-256. The saved MP4s are silent. Their luma SSIM8 of 0.9753 and 0.9754 on the hard scene compares 16 matched pictures against a previous HDMI reference, so it includes capture noise and compression. It cannot establish byte equivalence or audio quality.

Media time reached 101.574 seconds over 108.171 wall seconds in the control and 74.595 over 80.021 with the three-plane kernel. The latter still had 45.2 MiB available at the endpoint. Those endpoints cover different scenes and are excluded from the comparison. Playback froze around manual Stop in both runs, once via RPC and once via direct B. Cam Link stopped advancing, FTP and RPC stopped responding and all four S3 USB completion counters stalled. Both failures invalidate a clean shutdown pass. The older release had previously stopped successfully. The matching failure in the control prevents attributing it to the three-plane copy.

## Decoder isolation on the regular kernel

Replay one already fetched compressed prefix in RAM, re-open the same single-worker decoder each pass, and drain delayed pictures before counting output. Compare only runs in the same XBE and group, with matching packet PTS and lengths, expected output counts and no reference allocation fallback. Sum TSC deltas around packet send, receive and drain at 733.333 MHz. Times include preemption. There is no network, audio, pacing or rendering inside this window. Checksumming uses separate passes. The [runs](runs.csv), [timings](blocks.csv), [order and dispatch](dispatch.csv), [visible signatures](verification.csv), [worst stretches](stretches.csv) and [executable hashes](identities.csv) are separate so a build can be identified even if it was only staged.

| Trial and mask | Input | Control ms | Candidate ms | Throughput change |
|---|---|---:|---:|---:|
| tile25 / 16, SSE1 three planes | 362 at 25 | 12834.2 | 12640.9 | +1.53% |
| tile24 / 16, SSE1 three planes | 401 at 24 | 14690.5 | 14448.7 | +1.67% |
| stride25 / 16, fixed hint offsets | 362 at 25 | 12808.7 | 12736.1 | +0.57% |
| bench25 / 8, luma copy only | 362 at 25 | 12431.7 | 12424.9 | +0.06% |
| bench25 / 1, axial filter | 362 at 25 | 12431.7 | 12514.3 | -0.66% |
| bench25 / 2, diagonal window | 362 at 25 | 12431.7 | 12523.1 | -0.73% |
| bench25 / 4, chroma multiply reduction | 362 at 25 | 12431.7 | 12442.5 | -0.09% |
| bench25 / 15, all four | 362 at 25 | 12431.7 | 12604.9 | -1.37% |
| pick25 / 16, packed CABAC neighbour stores | 362 at 25 | 12470.0 | 12607.8 | -1.09% |
| pick25 / 27, packed and selected luma | 362 at 25 | 12470.0 | 12821.1 | -2.74% |
| long24 / 11, selected luma only | 1100 at 24 | 45137.9 | 45636.4 | -1.09% |

The first decoder series used 1344/672 pitches. Mask zero always denotes its paired control. In bench25 the low four bits select axial, diagonal, chroma and integer luma. pick25 narrows bit one to vertical half-pixel only. Its bit 16 selects packed motion-vector and reference-index writeback. In stride25 and tile25/24, 16 instead switches the whole macroblock implementation. The local High-profile filtered comparison (compareH) had more control variation than any improvement. Signatures are rotating 32-bit checks over all visible Y, U and V bytes, with padding excluded. Use them to detect a mismatch, alongside separate host reference tests. Exclude signature and microbenchmark passes from timing comparisons.

The 24 fps control averaged over 24 decoded pictures/s across the long prefix yet its slowest 100 packets reached **17.78 fps**. From packet 553 up to 1017 exclusive it accumulated **4.081 seconds** beyond budget, requiring 21.11% higher throughput for that span even before adding audio or presentation. Covering the deficit solely with ready 720p YUV420 pictures would take about 98 pictures or 129 MiB before padding, reference pictures, executable and audio. That exceeds the console's entire 128 MiB. The equivalent ideal budgets are 30.56 million cycles per frame at 24 fps and 29.33 million at 25 fps. A faster opening alone cannot establish sustained speed.

## From sampled PCs to assembly

The [previous OXOS measurements](../README.md) put quarter-pixel interpolation at 24.9%, chroma at 13.4%, CABAC at 9.1% and prefetch at 8.2% of video packet samples. Sampling itself reduced one measured window from 22.45 to 19.80 fps. The packet counters showed about 416,473 data fills and 220,242 L2 fills per packet and 39.36 resource stalls per 100 cycles. These counters describe different events and do not localize an individual miss.

[Matching instruction bytes](sampled.csv) from the original cDeepColorLayout1344 executable validate 1,318 addresses with 3,062 samples in the selected 0x11000 through 0x3ffff range of the cache capture. The reload at 0x270ad between hints had 21 samples. The PREFETCHT0 at 0x270d7 had 25 and the aligned luma load at 0x334b7 had 17. Sampling can skid past a stall. Inspecting [compiler annotations](spills.csv) gives [static spill counts](allocator.csv). The CABAC variant changed 311 stores and 646 reloads to 311 and 650. Constant displacements did remove address arithmetic in the hint sequence but whole-function spill counts changed from 122 and 554 to 127 and 553.

The [paired tile measurements](cycles.csv) use 256 invocations per sample, a warm-up and nine retained repetitions, reversing order. For 16x16 put with a 1408-byte stride the aligned hot integer copy improved from 83.58 to 63.64 cycles and dispersed copies from 980.66 to 782.07. The dispersed diagonal phase 10 improved 4.38%, while horizontal phase 2 lost 7.78%. These wins did not predict the cost of a complete decoder pass.

The three-plane path bypasses separate Y, U and V dispatch for one-reference full 16x16 progressive 8-bit 4:2:0 blocks. Both motion components must land on whole chroma samples. It rejects explicit weighting, out-of-bounds motion and misaligned luma stores. It schedules independent MOVLPS loads before MOVHPS then uses aligned MOVAPS stores, and alternates U and V in separate registers. The reference planes remain cached for later prediction. It handled 60,823 blocks on tile25 and 54,823 on tile24. The prefetch trial keeps the previous sequence of addresses, with literal displacements only at the specified pitches.

## Caching intermediate pixels

[Full-decoder host checks](host.csv) compared the first 240 visible frames of h2420, Parasite baseline18 and Babygirl baseline18. The reference, trace, three-plane and same-picture prediction cache each produced the same SHA-256 per clip across all visible planes. The MinGW x64 host shim widened pointer arithmetic only. Separate i686 tests exercised the actual Xbox code, including 1,024 full integer blocks and 39,200 cached prediction comparisons. No movie file was changed.

The 128-entry cache stores complete unweighted 8x8 or 16x16 luma predictions. It has frame generations, no temporary edge sources, and never inserts destination-dependent blends. On those host inputs it served **15 of 982,553** lookups despite 969,428 insertions. Repeated motion vectors often point to different absolute pixels. Retain only as a negative control.

[Request replay](locality.csv) models a perfect cache of unrounded horizontal or vertical samples and a second cache of origin-matched 4x4 pieces. Keys include the source allocation generation, axis and coordinates. Same-picture counts additionally require the current picture generation. Both ignore lookup and write costs. The eligible trace excludes integer phases, edge emulation and 4x4 dispatch. Host FilmA and FilmB averaged 7.98% and 9.57% theoretically reusable first-pass samples under the vertical-first model, falling to 4.08% and 3.00% for those small tiles. On High, reuse across immutable reference lifetimes could be higher, but requires safe eviction and pixel identity tracking.

[Horizontal-first MMX](source/strip.md) reuses the signed intermediate within each phase 6 or 14 prediction. It avoids searches and invalidation. The diagonal and clipped horizontal predictors share one six-tap pass, retaining full intermediate precision until the prescribed rounding and saturation steps. A second version rotates six MMX registers. Both passed 200,704 FFmpeg checks plus 4,096 independent arithmetic and protected-page checks each. The ordinary version reduces the expanded 16x16 phase 6 put path from 3,872 instructions to 2,793, from 160 packed multiplies to 84, and from 1,024 bytes of scratch to 672. The [source and reproduction notes](source/README.md) describe the experiments.

All changes here belong to the application or the FFmpeg experiment. No NXDK or XODK defect is established by these timings. There is no SDK tracker addition or default playback change.

## Same-pitch confirmation on the Xbox

The second pass used probeCombo, 1408/704 pitches and the same regular kernel with profiling off. The decoder pool still uses CPU addresses and per-generation skew. This isolates pitch and kernel selection without reproducing the GPU bank layout. New binary placement, dispatch and prefix lengths also changed across series. Avoid attributing a reversal solely to pitch. Times include a shared indirect macroblock dispatch. Timed passes used a forward and reverse sequence over the same packet bytes. The 25 fps prefix has 328 packets and the 24 fps prefix 320. For inter25 and inter24 the control totals were 11,586.45 and 11,517.76 ms.

| Mask | Change | 25 fps throughput | 24 fps throughput |
|---|---|---:|---:|
| 1 | Cache horizontal six-tap sums | +1.165% | -0.060% |
| 2 | Rotate six MMX registers | +0.828% | -0.346% |
| 4 | Three planes | -1.228% | -2.164% |
| 8 | Literal prefetch offsets | +0.127% | -0.641% |
| 12 | Three planes and offsets | -0.453% | -1.752% |
| 16 | Cache whole predictions, counters off | -4.691% | -5.104% |

Mask 20 is counted whole-prediction reuse and 24 is request tracing. In this probe the macroblock counter is common. The programmed column captures the initialized phase selection and the requested macroblock mode if any macroblocks ran. The counted cache and trace provide independent checks for those paths. Nine modes produced the same visible-plane signature across 115 pictures per title with zero layout fallback. xemu also matched all nine for 38 pictures of the local High sample (2087754320). Its direct YouTube attempt failed before decode. Only the physical device supplied timing.

The [strip timings](strip-cycles.csv) explain why large gains in isolation hardly changed playback. On the console a hot aligned 16x16 phase 6 put at pitch 1408 fell from 3,112 to 1,801 cycles, but dispersed inputs went from 4,839 to 4,799. The fixed sequence touches widely separated image locations. Memory locality, overlap and competing work materially change the payoff. Do not infer an exact miss penalty from these times.

Counted whole-prediction reuse served two of 128,790 lookups on Inside the CPU and none of 79,639 on Big Buck Bunny. The former evicted 112,398 live entries. Trace replay covered 317,112 and 222,381 eligible requests without loss. Only 4.77% and 2.78% of first-pass sample positions in the original vertical-first model repeated within a picture. Extending lifetime to an entire completed reference raises the ideal sample counts to 46.26% and 39.75%, but matching the exact 4x4 pieces drops those bounds to 8.00% and 7.27%. That upper bound assumes free lookup, storage and invalidation. Caching a whole picture does not solve this on its own.

Keep the three-plane copy, literal hints and full-prediction cache disabled. The small gain on one prefix warrants a longer matched comparison.

## Longer decoder replay

The same probe then ran 1,100 packets through drain on each source. It used control first on 25 fps and candidate first on 24 fps. There is one pair per stream. The selected change is the simple horizontal-first intermediate, mask 1. Both paths produced 1,100 pictures per run, with zero layout fallbacks. Video packet totals include preemption. They exclude AAC, display and transport.

| Source | Control wall | Horizontal-first wall | TSC throughput delta | Slowest 100, control / new | Worst cumulative deficit, control / new |
|---|---:|---:|---:|---:|---:|
| 25 fps | 42.055 s | 42.048 s | +0.014% | 21.33 / 21.43 fps | 1.931 / 1.905 s |
| 24 fps | 45.075 s | 44.565 s | +1.143% | 17.77 / 18.11 fps | 4.096 / 3.687 s |

The shorter 25 fps gain disappeared. The 24 fps candidate won 793 packet or drain comparisons and made the worst backlog smaller, but still needed about 19.07% more decoder throughput for packets 553 through 1016. The 25 fps candidate needed 10.85% more on 652 through 1090. Both estimates assume no additional lead-in buffer and exclude non-video work. The hardware is spending more time waiting for or processing the reference pixels than the best-case hot-tile measurements suggest. These tests cannot attribute every stall or prove a hard upper bound.

Run the [archive check](verify_archive.py) with Python 3.11 or newer to recompute the packet signatures, timing deltas, slowest windows, visible checks and matched-camera rates from these tables. Entries in the identity file include unlaunched builds. Only an associated series or capture supports a hardware claim.

## Static release with the horizontal intermediate

On the regular kernel, probeEndStrip started the 1280x720 25 fps YouTube stream in Fast mode. It used the original prefetch schedule and original whole-pixel dispatch. The only prediction change from the regular-kernel control was strip.o. The [finite input adapter](source/finite.py) also replaced the packet read with EOF after 1,390 decoded pictures. This allows delayed pictures to flush and the normal queues to drain without any user or RPC Stop. It does not simulate the remote server closing. There was no sampling, ongoing MCP query, per-packet recorder or playback benchmark logging. A direct launch request took 1.026 s. This is the RPC acknowledgment time.

| Static build | 120 to 548 | 648 to 1216 | Hard interval | Paired luma SSIM8 |
|---|---:|---:|---:|---:|
| [Earlier control](clean25v0.csv) | 25.029 fps | 21.340 fps | 26.617 s | 0.9753 |
| [Three planes](clean25vTile.csv) | 25.029 fps | 21.707 fps | 26.167 s | 0.9754 |
| [Horizontal intermediate](clean25vEndStrip.csv) | 25.005 fps | 21.973 fps | 25.850 s | 0.9754 |

All three recordings resolved 429/429 and 569/569 pictures in the respective windows. The hard interval on the last build needed 3.130 seconds beyond the source budget. Each clip was captured once, and the finite control could not be run. There is no attribution of the entire observed 0.63 fps difference to the filter. The more tightly controlled 25 fps decoder comparison showed only +0.014% over 1,100 packets. The shorter easy scene cannot support a sustained-playback claim.

The last Cam Link file contains 4,081 regularly spaced samples, 1,325 mutually matched IDs and 27 unassigned runs. The last accepted source ID is 1392 at sample 3660, held through the final 421 samples. Delayed pictures can appear after the input cutoff. Do not infer the status of IDs 1390 and 1391 or count the final hold as playback. This run also froze. All four direct S3 counters stopped moving and the title lost FTP and RPC. The recovered release log ended at fullscreen opening. It provides no decoded or submitted count, underrun total, CPU load, memory watermark or shutdown marker. The 24 fps whole-player repeat and the finite control were cancelled to avoid further freezes. The manual Stop command is unnecessary for reproduction. This does not identify a GPU, audio, network, thread or SDK fault.

Before the next live trial, isolate the shared exit path with a local file and the simpler upload path. In a diagnostic build only, persist markers around worker return and join, the bookmark callback, audio teardown, release of texture leases and fences, and destruction of the prefetch lanes. Confirm which marker is reached before changing fence behavior or lifetime rules. Avoid another unattended playback loop until shutdown is reliable.

### Recheck the evidence

Run the following from this directory. The first check uses only archived text. To repeat the second, install Python 3.11+, NumPy and FFmpeg on the host and supply local capture markers and the traced reference. The companion marker's final line is the path to its MP4. Keep recordings and unstripped executables private. The reference directory needs bankFusion25-capture.txt and bankFusion25.bin from the same trace. The input directory contains clean25v0-capture.txt, clean25vTile-capture.txt and clean25vEndStrip-capture.txt. The [reference method](../hdmi/README.md) explains the image and timestamp correspondence.

```sh
python -B verify_archive.py
python -B compare_clean.py --input /path/to/markers --reference /path/to/reference --output /path/to/scratch
```

Use the regular surface ring trial with the Fast selector and no instrumentation for the static tests. For the finite variant, run the following against the prepared scratch input and compile the resulting file in its place. The output must be a new file.

```sh
python -B source/finite.py /path/to/prepared/XboxMP4.cpp /path/to/scratch/XboxMP4.cpp
```
