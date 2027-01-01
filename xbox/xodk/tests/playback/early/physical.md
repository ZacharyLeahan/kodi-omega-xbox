# Earlier H.264 prefetch on a physical Xbox

**Decision. Keep the existing reference prefetch.** The early helpers increased decoder time on both streams. This is a negative result for these schedules and their safeguards. It cannot isolate the cost of each hint from its address checks, cache residency, instruction pressure or opportunity for overlap.

Regular kernel, 128 MiB, XODK Release diagnostic, no OXOS, no display or audio. Omega requested 1280x720 H.264 directly. The [six-mode probe](README.md) uses 1408/704 pitches. Fast relaxes deblocking and sets FFmpeg FAST. It requests every picture. We checked a 115-packet prefix separately on each source, then measured 1,100 packets retained in RAM, twice per selector in order 012345543210. The external collector checks for idle after a fixed estimate and backs off while the title is still busy. This can add a small load late in a run. Use a separate clean build for acceptance.

| Reference schedule | 24 fps total ms | Gain | 25 fps total ms | Gain |
| --- | ---: | ---: | ---: | ---: |
| Existing late | 46,284.6 | control | 42,710.2 | control |
| No reference hints | 47,439.2 | −2.43% | 44,597.5 | −4.23% |
| Early luma | 50,284.3 | −7.95% | 47,346.9 | −9.79% |
| Early three planes | 50,368.8 | −8.11% | 47,146.2 | −9.41% |
| Suppress overlap | 50,877.8 | −9.03% | 47,697.1 | −10.46% |
| Existing plus early coded luma | 47,342.4 | −2.23% | 43,928.9 | −2.77% |

Times average the two packet sums in each arm, excluding final drain. The ranges for the old and challenger schedules never overlap on either source. The same policy wins in 24 fps packets 553–1016 and 25 fps packets 648–1099. All 12 checked passes agreed within each title. All 24 timed passes decoded all 1,100 pictures with zero reference fallback. The short check does not hash the entire timed stream. Results in other binaries can differ because of their own code placement and instrumentation.

The control decoded 23.77 and 25.76 fps. Its worst consecutive excesses were 4.820 and 2.343 seconds respectively. Even the higher average misses a sustained deadline. Giving ten periods of credit requires about 29.14% and 11.11% higher uniform decoder throughput for the two recorded traces. This models time credit, not measured queue occupancy. The pending display queue, the decoder's picture queue and the actual lead of submitted audio can all differ. See [capacity](../capacity/README.md).

[Executable and payload identities](physical/passes.csv) · [timed phases](physical/windows.csv) · [limits](physical/limits.csv) · [24 fps packets](physical/timeE24-packets.csv) · [25 fps packets](physical/timeE25-packets.csv). Run `python -B ../capacity/ramcheck.py physical` here. Reproduce the hardware run as in [the probe instructions](README.md), including the CPU and command-order controls. The stream URLs are resolved at runtime. Compare payload digests before pooling trials. No stream, recording or request credential is required for the table check.
