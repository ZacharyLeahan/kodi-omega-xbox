# Physical two-plane prediction and B-skip timing

**Keep separate chroma calls.** [The host checks](README.md) established a valid combined path and one fewer MMX state transition for eligible pairs. On the Xbox that did not buy time.

Regular kernel, upgraded 128 MiB Xbox, OXOS disabled, RAM only. FFmpeg Fast 8-bit High 4:2:0 at 1280×720, loop filter skip 48, no dropped frames requested. The measured titles were Big Buck Bunny at 24 fps and Inside the CPU at 25 fps. The test uses 1408/704 pitches. The four paths within one title used the same verified packet prefix twice in opposite orders. The controls have different code placement from the [six-way prefetch title](../early/physical.md). Never attribute differences between executables to a single change.

| Variant | 24 fps total ms | Throughput change | Hard 24 | 25 fps total ms | Throughput change | Hard 25 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | 44,375.3 | — | — | 41,354.5 | — | — |
| Spatial B-skip | 44,596.4 | −0.496% | −1.149% | 41,187.9 | +0.404% | −0.154% |
| Paired UV | 44,980.6 | −1.346% | −1.677% | 41,949.2 | −1.418% | −1.626% |
| Both | 44,664.0 | −0.646% | −1.625% | 41,240.9 | +0.276% | −0.525% |

Means exclude final drain. Hard intervals are packets [553,1017) at 24 fps and [648,1100) at 25 fps. Both orders lose for paired UV alone, 1.25–1.44% at 24 and 1.32–1.52% at 25. Spatial alone wins the easier 25 fps prefix on balance but increases peak excess from 1.648 to 1.682 s across all 1,100 packets. At 24 fps peak excess grows from 3.749 to 4.018 s. The busiest intervals are decisive.

[Identities and pass counters](physical/passes.csv) cover all 24 passes. Each checked arm matched the same 115-picture signature per source, also agreeing with the prefetch probe. All 16 timed arms returned 1,100 pictures with no surface fallback. Only the separate prefix was hashed. No display, mixer or delivery cost is included. Check [packet windows](physical/windows.csv) and [time budget](physical/limits.csv) with `python -B ../capacity/ramcheck.py physical`. [Reproduce the probe](README.md). The incremental cost could reflect instruction footprint, eligibility and call setup as well as the body. No cache-miss count was measured.
