# Carry-chain checksums on the retail kernel

Regular-kernel physical Xbox, upgraded 128 MiB, same hardware and wired HTTP Range source as the [film matrix](../../../movies/README.md). Profiling off, measurement counters on, no continuous polling. [Controls](../controls.md) give the code, license and compiler checks. [Trial totals](runs.csv) give SHA-256 for each image and receipt. [Source windows](windows.csv) use the same ordered pictures in every comparison.

Start Bunny, seek at about 3.5 s to 91% on Q3 or 84% on Q5. Drain to natural EOF and wait for idle before retrieving the trace. Recreate both CSVs using [takes.py](../../../meter/takes.py). Count every short mixer read, even when no APU transfer is missing. That total includes opening and seek recovery. Compare only the specified picture spans for frame rate. The chosen working set depends on free pages at open. Pair runs with equal queue limits, especially when differences are small.

* Q3, 586–605 s. With 17 slots, rebuilding stock in front of the archive yielded 25.4776 fps. The hinted carry chain achieved 25.6885 fps (+0.83%) and cut total missing mixer audio from 3,392 to 3,179 ms. Stock archive repeats at 18 slots gave 25.5922 and 25.4776 fps. Bare arithmetic and lwIP algorithm 3 stayed inside that range. Every version saturated the CPU in this window. Even the best needs another 16.8% throughput to reach 30.
* Q5, 18 slots each. Hint versus packaged stock moved 29.7107 to 29.7928 fps at 542–566 s and 29.7128 to 29.7906 at 586–605 s. Whole-trial mixer deficits fell from 21 to 14 blocks of 1,024 frames at 48 kHz (448 to 299 ms). Both fail. These are seeks into the tail. [Complete playback](../../../movies/README.md) has a different buffer history.

All runs returned to idle with complete windows, no read errors and no APU drops. Keep this substitution opt-in. One forward pairing and a host arithmetic benchmark cannot establish an SDK win. No inference about link disconnects follows from these timings.
