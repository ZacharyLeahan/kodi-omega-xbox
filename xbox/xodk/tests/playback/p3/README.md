# Native 720p AVC on a 733 MHz original Xbox

**The renderer can keep pace on the easy opening. The decoder still falls behind on demanding sections.** All sources here are 1280x720. No test labeled playback uses adaptive dropping or non-reference skipping. The direct GPU path changes where the display reads a completed picture. FFmpeg still reconstructs every frame on the CPU. No external transcoding or Invidious server was used.

[Assembly and intermediate pixel experiments](assembly/README.md) | [Interactive timeline](pictures.html) | [Measurement method](methods.md) | [Historical sources](history.md) | [Executable identities](builds.csv) | [XODK profiling issue](XODK-PROFILER.md)

## Normal kernel, tracing enabled

The two YouTube streams are [Inside the CPU](https://www.youtube.com/watch?v=IAkj32VPcUE) at 25 fps and [Big Buck Bunny](https://www.youtube.com/watch?v=YE7VzlLtp-4) at 24 fps. These are opt-in experimental builds. Fast disables in-loop deblocking and sets the FFmpeg fast flag. This is an explicit quality tradeoff even with every presentation timestamp present. Normal retains ordinary filtering.

| First 600 consecutive picture timestamps | 25 fps | 24 fps | Median 25 fps draw cost |
|---|---:|---:|---:|
| Previous CPU layout, initial run | 22.13 | 20.80 | 6.02 ms |
| Previous CPU layout, repeated after reboot | 22.74 | | 5.70 ms |
| Same layout with SSE1 streaming upload | 23.40 | | 4.53 ms |
| New exact chroma interpolation, old upload | 22.98 | | 5.74 ms |
| New chroma and shifted prefetch, old upload | 23.09 | | 5.73 ms |
| GPU allocation bank, ordinary upload | 22.67 | | 5.74 ms |
| Same bank, one fenced texture set | 24.58 | 22.29 | 0.32 ms |
| Same bank, three fenced sets | 25.09 | | 0.32 ms |
| Three sets, new chroma and fused quarter-pixel filtering | 24.99 | 22.91 | 0.32 ms |

The [matching data](prefix.csv) use 599 intervals between the first and 600th submitted pictures. Packet PTS and size signatures match by title. The first and last draw can land on opposite sides of a refresh interval. Values just above 25 indicate timing variation. Small differences between kernels are inconclusive. In particular the combined motion changes did not beat the ring-only opening on the 25 fps stream. The longer runs test the combination as a candidate. The one-set path fell back 63 times over its 816-picture checkpoint. The standalone three-set trial submitted 830 directly and needed no copies.

| Longer Fast playback | Checkpoint | New draws | Rate | Clock speed | Empty queue transitions | CPU | Low free RAM |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ordinary upload baseline from [the prior pass](../film/STREAMS.md), 25 fps | 95.15 s | 1,990 | 20.92 | 0.837x | 758 | 99.59% | 42.50 MiB |
| Three sets with fused motion, 25 fps | 110.03 s | 2,611 | 23.73 | 0.950x | 289 | 97.38% | 39.55 MiB |
| Three sets with fused motion, 24 fps | 70.23 s | 1,514 | 21.56 | 0.898x | 308 | 93.05% | 38.74 MiB |

The older long baseline has a different endpoint. Use the 600-picture test for paired comparisons. Both longer GPU runs reported zero copy fallbacks and no late or overflow drops through the checkpoint. The complete buffered traces include 2,611 and 1,559 distinct consecutive timestamps, respectively. They include the time between the last checkpoint and stop. Their longest holds were 144 and 260 ms. With **normal filtering**, the shorter checkpoints were 569 pictures in 29.07 s (19.57 fps, 293 audio queue transitions) and 571 in 29.74 s (19.20 fps, 181 transitions). See [all runs](workloads.csv) and [100-picture intervals](sustained.csv).

The numbered local High-profile test eliminates YouTube and TLS. All 480 pictures took 23.778 s with ordinary CPU uploads versus 21.390 s with one borrowed set. Queue transitions fell from 400 to 211. The latter recording independently shows all 480 IDs in order over 21.35 s measured first-to-last. The 20-second source remains slow. The direct test used 445 imports and 35 uploads. Twenty-five uploads were due to a busy GPU set. Others may use ordinary storage after contiguous allocations are exhausted.

## Clean Release on the regular kernel

The final candidate used the three-set ring and fused motion path with the added recorder, per-draw counters and test writes removed. The SHA-256 starts with `cf8020ff7118`. These are **player clock advances between boundary requests**. They do not measure unique presentations. The instrumented column uses equivalent requests on the regular kernel with the in-app recorder. Neither run used OXOS sampling or continuous polling.

| YouTube input | Clean media / elapsed | Clean speed | With recorder, media / elapsed |
|---|---:|---:|---:|
| 25 fps Fast | 103.909 / 109.401 s | 0.950x | 103.837 / 109.699 s |
| 24 fps Fast | 64.222 / 72.073 s | 0.891x | 64.818 / 72.087 s |
| 25 fps Normal | 24.999 / 32.327 s | 0.773x | 24.594 / 32.085 s |
| 24 fps Normal | 25.216 / 33.074 s | 0.762x | 25.170 / 32.513 s |

The small differences go in both directions. One pair per condition cannot resolve the recorder overhead below ordinary run and request variation. The separate OXOS sampler comparison is below.

* [25 fps HDMI](hdmi/clean25.json) has 3,841 saved camera samples in 64.00 s. The difficult stretch from picture 648 to 1,216 resolved all 569 pictures, 568 intervals in 26.433 s, **21.49 fps** versus 21.62 in the recorded reference. An earlier static title produced ambiguous and reversed image matches. Exclude that section from exact claims.
* [24 fps HDMI](hdmi/clean24.json) has 2,461 samples in 41.00 s. Pictures 285 to 378 resolved all 94 pictures, 93 intervals in 4.233 s, **21.97 fps** versus 22.41 in the reference. Slow fades prevent reliable identification across the whole recording. Neither recording has a saved sample timestamp gap or an audio track.
* On local numbered 720p24 clips, both [Baseline](hdmi/cleanB-marker.json) and [High](hdmi/cleanH-marker.json) showed all 480 IDs in order. The 479 intervals took 19.950 s and 21.133 s respectively, **24.01 and 22.67 fps**. Only this short Baseline control sustained source cadence.
* In a separate 60-second local control test, direct S3 A paused at 4.501 s with picture 108 held and resumed at 109. A 55% seek landed at 792 (33 s), then B stopped playback. A separate native 25 fps backward seek to 35 s reported 39.752 s about six seconds later. That is a responsiveness check, not a precise seek latency.

See the [capture inventory](hdmi.csv), [offline method](hdmi/README.md) and [reserve calculation](reserve.csv). The recordings stay private.

## Where the time goes

* [521 of 583 memcpy hits](ox25cache/memcpy.csv) in the new cache trace belong to StoreTexels through glTexSubImage2D. Edge emulation accounts for 47. The previous capture independently showed 445 of 498 hits in uploads. The main thread spent about 6.06 ms of actual scheduled time drawing before direct sampling. The video worker spent about 38.83 ms per packet on the matched sample. Even 100% removal of that draw cost leaves about 1.17 ms out of 40 for AAC, transport, synchronization and other work in that profile. Recorded costs include instrumentation.
* [The expensive 949-byte B picture](packet-comparison.csv) at source position 232 took 62.26 to 63.74 ms of scheduled worker time across four captures. Its 821,459 L1 data line fills in the cache capture were nearly twice the per-packet average. It also cost 52.46 ms on the standard kernel in the RAM test. These [packet times](selected.csv) include preemption. Compression ratio alone does not predict difficulty.
* Across [12,899 samples](sample-leaves.csv) taken inside matched video packet calls, quarter-pixel interpolation accounted for 24.9%, chroma motion compensation 13.4%, CABAC 9.1% and prefetch 8.2%. On position 232, 50 of 131 samples involved quarter-pixel code including 22 two-dimensional low-pass samples. Optimizing only integer copies or entropy decoding leaves most of the motion work intact.
* [Cache, bus and stall counters](matched-phases.csv) show about 416,473 data and 220,242 L2 fills per packet. Resource stalls ran at 39.36 events per 100 cycles for packet work and 71.51 for the draw. Bus events have different semantics from byte counts. The partial-register counter spiked only while sampling. The [periodic heap scan](XODK-PROFILER.md) accounted for 24.72 ms of avoidable main-thread work once every 60 recorder frames. The profiler-off OXOS control reached 22.45 fps on draws 170 to 330 versus 19.80 during the cache recording.
* [One XBE, one set of 362 compressed packets](hints.csv) compared five prefetch choices, flushing the codec between passes. The original 32-byte policy took 12.708 and 12.713 seconds at the beginning and end. No hints took 13.080, reference-only 12.729, a shifted reference position 12.766 and a doubled line distance 12.942. Retain the original default. A hot prefetch instruction can be doing useful work.

## The measured decoder limit

At 733.333 MHz a 25 fps picture has 29.33 million cycles and a 24 fps picture 30.56 million. With 3,600 macroblocks per picture, that leaves roughly 8,148 or 8,488 cycles per macroblock for the whole application. Use the [RAM test](drains.csv) as a diagnostic for this decoder and layout. It is not a bound on future implementations.

| Fast video only | First 600 packets | Next 500 | All 1,100, including flush | Slowest 100-packet block |
|---|---:|---:|---:|---:|
| 25 fps | 28.85 | 24.16 | 26.51 | 22.42 |
| 24 fps | 28.93 | 20.99 | 24.68 | 18.32 |

The worst contiguous deficits in this [queue calculation](reserve.csv) were 43.03 and 91.78 pictures. Storing just the visible 4:2:0 bytes would require 56.72 and 120.99 MiB before adding stride, reference pictures or audio. The actual player had about 39 MiB free at its low points. Moving one more queue to RAM cannot make these streams reliable at source cadence. To match the worst measured stretches without prebuffer, the current video-only implementation would need roughly 10% and 20% more throughput respectively, before the remaining player costs. Bursts can be absorbed when there is spare time around them.

## What to keep

Keep the guarded three-set approach as an opt-in experiment. The [fence and alignment recipe](../../../player/pentium3-trial/ring/README.md) retains the actual AVBufferRef, checks every span, flushes CPU writes and waits for GPU retirement before reuse. Its private XODK internals, global cache flush, conservative timeout behavior and unresolved small [HDMI color difference](bank25/README.md) preclude default adoption. A supported external-plane import and retirement API and the periodic profiler opt-out are actionable XODK proposals. The tests establish no new NXDK defect.

The independent [CPU kernels](../../../player/pentium3-trial/fusion.md) passed 200,704 host checks. A host block test alone cannot prove full decoder bit-exactness or Xbox throughput. The remaining promising work is reducing overlapping six-tap filtering and reference traffic on fractional B pictures. Any strip cache needs measured reuse after accounting for its own reads, writes and 128 MiB footprint. Avoid unguarded surface reuse, treating B-frame discard as success, or claiming native GPU decode. The safe current choice for difficult native streams remains a lower AVC representation. For local 720p material, prefer a tested one-reference, no-B, CAVLC Baseline encode and validate the busiest scenes. See the [real film trials](../film/README.md) for encoding limits.
