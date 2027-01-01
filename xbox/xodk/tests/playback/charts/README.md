# How much could faster presentation buy for 720p24 AVC?

Regular-kernel physical Xbox, 128 MiB, profiling off, 720p output, Release with measurement counters, XBE `a19b0134`. The only difference from `f9ca3be1` is an [unused YouTube error observer](../stream/status.md). Local and wired HTTP use the standard MP4 path with real AAC stereo, normal H.264 filtering and no deliberate skip. Pair each file with itself across transports. The two encodes differ in duration, bitrate and coding tools. This is not an isolated CABAC test and neither chart is a movie or a YouTube session.

| Input | Ordered pictures | Phase errors | During playback, CPU and minimum free | Missed mixer audio | Slowest 5 s |
| --- | ---: | ---: | --- | ---: | ---: |
| High disk | 1,440 of 1,440 | 501 | 99.81%, 23.94 MiB | 5,674.7 ms | 20.870 fps |
| High HTTP | 1,440 of 1,440 | 548 | 99.82%, 25.07 MiB | 6,122.7 ms | 20.809 fps |
| Baseline disk | 480 of 480 | 0 | 68.40%, 24.80 MiB | 0 | 24 fps |
| Baseline HTTP | 480 of 480 | 0 | 70.37%, 26.70 MiB | 0 | 24 fps |

The High clip ran at 21.930 and 21.776 fps. Both worst windows began at source time 22.625 s. Mean throughput needs 9.44% more on disk and 10.22% on LAN. Those five seconds need 15.0% and 15.33% with zero lead. The disk path already drew 1,430 pictures directly from the decoder bank, the LAN path 1,427. Subtract even the full measured time in every draw, including possible preemption, and the schedule remains 5.14 and 5.59 seconds late. This is a fixed-schedule sensitivity calculation. It does not price a different decoder or all possible renderer work. Baseline needed 157 and 155 uploads respectively in just 480 pictures. Yet every alternating three/two blank interval landed correctly. The displayed 23.99 fps is the finite endpoint rounding of this cadence.

All four tests reached natural idle, no APU underruns or drops. Never use the device counters alone to infer mixer continuity. The 20 s Baseline results warrant a real-movie test. They do not qualify arbitrary 720p24 H.264.

## Reproduce

Match [h2460.mp4 and b2420.mp4](../fixtures.csv) by hash. Start at zero, let each run finish before recovering its one private trace. Use [takes.py](../meter/takes.py) with the image and receipt arguments for [runs.csv](runs.csv) and [windows.csv](windows.csv). Start in this folder and reproduce [phase.csv](phase.csv) using

~~~sh
python -B field.py OUT.csv 1440,avcL.bin 1440,avcN.bin 480,baseL.bin 480,baseN.bin
~~~

The exact sequence checker requires all timestamps to agree with the expected picture number within one microsecond, including the first picture. It counts blanks against the rounded absolute slot for each source interval. The five-second window uses 120 elapsed intervals, with the next picture as the right boundary. A negative draw subtraction on capped playback cannot measure the actual CPU reserve.
