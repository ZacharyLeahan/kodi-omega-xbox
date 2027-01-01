# Physical B-prediction timing and the remaining budget

Regular 128 MiB Xbox, 733 MHz, no OXOS, Fast 720p H.264, 1344/672 CPU pitches. [Spatial](README.md) uses a specialized motion predictor for eligible CABAC spatial B-skips. [Pair](../pair/README.md) removes a copy in implicit weighted prediction. It is unrelated to [combining U and V](../uv/physical.md). The old paths remain ineligible-case fallbacks. This comparison has no GPU, audio or network fetch in the timed decode.

| Mode | 24 fps ms | Change | Hard 24 | 25 fps ms | Change | Hard 25 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Control | 44,759.8 | — | — | 41,463.5 | — | — |
| Spatial | 45,129.4 | −0.819% | −1.320% | 41,688.0 | −0.538% | −0.514% |
| Pair | 44,604.4 | +0.348% | +0.004% | 41,392.8 | +0.171% | +0.132% |
| Both | 44,578.6 | +0.406% | −0.402% | 41,178.6 | +0.692% | +0.408% |

Each time averages two complete sums of 1,100 packets, excluding drain, in order 01233210. Changes are throughput ratios. Hard windows are packets [553,1017) and [648,1100). Both combined passes beat the control overall on both sources. They lose about 94 ms in the difficult 24 fps section. Pair alone saves less than a millisecond there. Do not promote based on opening scenes. Test at the renderer pitch before revisiting a small gain.

The 25 fps timing request initially returned no compatible stream. This failed before the run and counts as an open failure. One retry supplied the exact same compressed digest as the other 25 fps probes. On each source all four selectors agreed on a checked 64-packet prefix, then all eight timing passes decoded 1,100 pictures with no fallback. No full-picture signature ran in timing mode. See [identities](physical/passes.csv), [windows](physical/windows.csv) and [limits](physical/limits.csv). Use [the isolated build and collector](README.md), then `python -B ../capacity/ramcheck.py physical`.

## What would ideal selection buy?

[Offline counterfactual](../capacity/envelope.csv). From the capacity directory run `python -B envelope.py --out NEW.csv`. The script rechecks the 84 passes from this, [the prefetch](../early/physical.md) and [the chroma](../uv/physical.md) studies. The computed envelope uses the 56 timed passes. It checks each 1,100-packet payload digest, PTS and size identity and filter policy first. Some of the 14 mode entries are controls in different layouts. The comparisons across binaries below bound these particular recorded traces. They do not isolate a stride change.

| Selection rule | 24 fps mean | Worst excess | Further gain with 10 slots | 25 fps mean | Worst excess | Further gain with 10 slots |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Lowest total measured mean | 24.79 | 3.749 s | 23.34% | 26.71 | 1.718 s | 7.64% |
| Best mean on each packet, modeled | 25.29 | 3.499 s | 22.18% | 27.24 | 1.351 s | 5.59% |
| Best individual time on each packet, modeled | 25.64 | 3.232 s | 20.82% | 27.66 | 1.106 s | 4.21% |

The last row gives perfect foresight, free switching, favorable measurement noise and no displacement of reference state. No build can claim those rates. Even here the dense intervals require about 1,833 and 351 nominal clocks per macroblock saved after granting ten periods of initial lead and zero time for anything else. Add 2 ms of application cost per picture and the additional throughput needed increases to 26.67% and 9.56%. See [assumptions](../capacity/README.md). The arithmetic assumes 3,600 macroblocks, constant frame rate, one picture per packet in aggregate and 733 MHz. A new algorithm can beat this collection of measurements. Selecting among the existing routines alone is an unlikely route to full speed.
