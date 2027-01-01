# How much can extra pictures in RAM hide?

These calculations use the [older 720p in-memory decoder trials](../p3/assembly/README.md#longer-decoder-replay) on a 733 MHz 128 MiB Xbox. The inputs are sequences of measured packet service times. No audio, network, wall-clock presentation or implicit picture dropping is simulated. The Fast trials relax H.264 filtering. The file columns m0, m1 and m11 identify the selectors in the original [run table](../p3/assembly/runs.csv). The historical signature uses packet metadata and has weaker identity guarantees than newer payload hashes.

## A deliberate advantage for the decoder

Give the decoder a full lead worth `q` picture periods before any difficult run. Let it recover that entire lead whenever spare time allows. Let `P = 1000 / FPS` and let `c` be a hypothetical fixed number of milliseconds of other work per packet. Every contiguous interval of `n` packets must satisfy

~~~text
sum(packet_ms) / speed_multiplier + n * c <= (n + q) * P
~~~

For each multiplier, accumulate elapsed decode time minus the nominal budget for a packet. Reset to zero whenever the CPU has caught up. This discards unbounded credit from easy opening scenes. Find the smallest multiplier at least one that caps the peak excess at `q * P`. Check the answer by brute force on short randomized series. A larger RAM pool would also need the right decoded audio and scheduling coverage to realize this credit.

[Reproduce the results](earlier.csv) with Python from this directory.

~~~sh
python -B test-headroom.py
python -B headroom.py 24=../p3/assembly/long24-packets.csv 24=../p3/assembly/end24-packets.csv 25=../p3/assembly/end25-packets.csv --out NEW.csv
~~~

## What the model changes

| 1,100-packet Fast trial | Mean decoder fps | Peak excess at recorded speed | Active 4:2:0 image equivalent | Speed gain needed at 10 slots | Limiting interval at that gain | Gain with 2 ms extra work |
|---|---:|---:|---:|---:|---|---:|
| end24 m1 | 24.69 | 3,687 ms | 116.67 MiB | 23.13% | [553,815) | 29.10% |
| end25 m1 | 26.16 | 1,905 ms | 62.79 MiB | 8.66% | [658,1064) | 14.24% |

The experimental 720p Fast player sets a ten-picture ceiling and a shorter startup audio lead. Actual credit can be much lower. Twelve, 24 and 48 slots are sensitivity checks. Even 24 perfect slots would still need 17.13% and 5.16% faster decoding with zero other costs. Active sizes omit padding, executable, decoder state, audio and GPU reservations. An image equivalent is a way to express time debt in memory units. It does not identify an allocatable buffer or a measured resident set.

The older **19.07%** for end24 m1 averages over [553,1017), where the original peak accrued. After uniform acceleration the limiting interval shifts to a denser subset. That is why even a perfect ten-slot lead can still require a higher rate on the shorter span. At 25 fps the corresponding earlier estimate was **10.85%** on [652,1091). The extra credit helps that steadier workload more.

The calculation charges one nominal slot per input packet in decode order and excludes drain. It assumes constant frame rate, one decoded picture per input in aggregate and no large reorder delay. Packet completion and picture availability can differ near a boundary. Separately measured audio, networking, cache effects, PTS reorder and allocation pressure can change the outcome. A targeted algorithm that accelerates expensive frames disproportionately can beat these uniform-speed figures. These estimates apply to the measured service-time sequence.
