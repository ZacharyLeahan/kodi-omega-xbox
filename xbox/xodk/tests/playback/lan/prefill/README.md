# How far can a larger LAN movie buffer help?

**Try scheduling on Sintel first.** More RAM by itself gives the producer no reason to stop refilling during a peak. A 12 MiB ring plus a small reduction in receive cost is worth testing before a 20 MiB ring that takes memory from decoded pictures. Big Buck Bunny needs substantially less CPU work or a different delivery path. These are predictions from the original 2 MiB trials. No larger-ring console results are claimed.

## Predictions to test

| Film at Q3 | Largest contiguous LAN busy excess | Source interval | Minimum extra compressed lead in the model |
|---|---:|---:|---:|
| Big Buck Bunny, 1280×720p30 | 4.437 s | 542–604 s | At least 97.46 MiB, still infeasible in 23 bins |
| Sintel, 1280×546p24 | 0.643 s | 838–871 s | 13.98 MiB above the original ring |
| Tears of Steel, 1280×572p24 | 0 | No positive interval | 0 at one-second resolution |

All three pairs used the same measured title on a regular-kernel 128 MiB Xbox with 720p60 output. The [input checks](inputs.csv) retain the six media, title and event trace identities. Every expected timestamp was recorded. Mixer shortages on LAN were **7.339 s**, **0.640 s** and **zero** respectively, versus zero locally. A busy excess is a scheduling constraint over a particular interval. It is neither a count of lost pictures nor a prediction of how many audio samples will be missed.

* **Big Buck Bunny has two connected peaks.** At 542–566 s the extra work over the local time budget was 3.793 s. The next 19 s offered 2.513 s to recover. At 585–604 s a further 3.157 s was needed. The two peaks consume 88.19 and 70.63 MiB. Preventing all new receives across both peaks while also covering the intervening content would require 186.02 MiB up front. A 20 MiB ring adds 18 MiB. Even crediting the entire increment at 46 ms/MiB moves at most 828 ms of CPU work out of any one interval. The combined peak still leaves **3.609 s** unexplained by additional buffering. The shorter 435–438 s pocket needs only 6.48 MiB for complete receive deferral. [Window evidence](windows.csv)
* **Sintel needs lead earlier than the worst mixer symptoms suggest.** Starting with no extra inventory and allowing 8 MiB/s of application data, the latest modeled fill starts around 822 s. At 828 s the model already needs 13.76 MiB extra, then 13.98 at 835 and 838, 10.46 at 852, 5.43 at 857 and zero at 871. This is an offline lower envelope for testing scheduling, never a title-specific policy. A seek directly into the peak invalidates the primed case. Acquiring 14 MiB at 8 MiB/s from empty takes at least 1.75 s before allowing for other work. [Per-second schedule](sintel.csv)
* **A constant cap is fragile.** In 838–871 s Sintel consumes 130.08 MiB. Retaining the original 2 MiB allowance, the 20 MiB case needs at least 3.397 MiB/s mean refill. The aggregate CPU budget permits about 3.519 MiB/s. Starting full, a flat 3.5 MiB/s still leaves a transient 96 ms excess. Applying that same cap ten seconds earlier consumes the extra allowance by the 864 s boundary. The existing pulse credit alone, if continuously limited at 64 KiB per 128 ms, would cross from a full 20 MiB to the 256 KiB urgent threshold in about 5.88 s after 838. Real pulse logic releases the cap on lower load, stale samples or urgency. [Flat-rate sensitivity](flat.csv)
* **The 20 MiB scenario has little protection to spare.** Insert one hypothetical full second of zero arrivals anywhere after four seconds, keeping normal service outside it. The worst placement in Sintel is 834 s and needs 18.35 MiB extra. Two seconds starting at 831 require 22.50 MiB extra. This tests a hypothetical fault. The original traces provide no evidence of that outage. [Single-fault bounds](outage.csv)

## CPU and RAM tradeoff

At 46 ms per movable MiB, 12 MiB total still leaves a 183 ms shortfall on Sintel. In the model, reducing receive cost by **3.35%** while using that extra 10 MiB closes it. Alternatively the same fit requires savings equivalent to 0.67% of the local busy time in every bin. With 20 MiB, Big Buck Bunny still needs savings equivalent to 13.82% of local busy time under this stricter no-carry test. These percentages describe complete workloads. An individual decoder function would need a larger gain. [Capacity scenarios](tiers.csv)

The measured LAN worker lows were 24.94 and 25.35 MiB free. Holding all else fixed, 12 MiB leaves 14.94 and 15.35 MiB, while 20 leaves 6.94 and 7.35 MiB. The DMA bank normally wants 12 MiB free *after* adding a slot. Actual queue size changes with memory at open. For Sintel, the current half-RAM rule could reduce the 750 ms audio target by 167–208 ms at 12 MiB or 292–333 ms at 20 MiB. The latter exceeds the 185 ms modeled CPU surplus if all 18 extra MiB can be shifted. Audio reserve and CPU time do not trade one for one. Check actual LIMIT, PRE, HIGH, peak queued audio, direct draws, minimum free memory and mixer counters for every arm. See the existing lab's `lan/timing/sensitivity.csv`.

## Model and limits

Start from [measured source intervals](slots.csv), including the fractional tail between the last integer second and the last video timestamp. Each interval contains interleaved compressed MiB D from MP4 sample offsets, target ms T from local draw elapsed time, L local busy ms and N LAN busy ms, each computed as elapsed minus idle. Demand timing is a proxy. Decoder queues, AVIO, audio interleaving and TCP change the true arrival times. The model treats the observed 2 MiB run as the baseline and protects its existing buffering. The exact occupied amount was not logged.

Assume moving a MiB out of an interval removes c ms of work and moving it earlier adds that cost there. Test 40, 46 and 55 ms/MiB. This marginal cost includes scheduling differences between local and LAN and is only partly movable in reality. The [separate 91% seek replay](repeat.csv) on the same title gave 47.54 ms/MiB for B3 586–605 s, close to 46.14 for the full film. The paired hot 19 s of Sintel gave 44.38. R is a hypothetical usable rate of 4–11.25 MiB/s, never a measured payload rate. For each bin the largest affordable change z in extra inventory is bounded by both CPU and wire capacity.

~~~text
z = min(R*T/1000 - D, (T - N)/c)
need[end] = 0
need[i] = max(0, need[i+1] - z[i])
~~~

The largest need is the minimum added storage under these assumptions. The required inventory must be reachable from empty at the beginning. A bin with z below −D would require a negative receive rate, so the requested schedule fails even with unlimited storage. For such rows the computed amount is only a relaxed lower bound. At the default settings, B3 is infeasible. Scheduling jitter and other non-movable work can explain the invalid bins. The [CPU floor](tiers.csv) is the largest of zero, maximum contiguous sum of N−T minus c times added capacity, and maximum contiguous sum of N−T−cD. The gain scenarios either subtract a fraction of L or reduce the cost of actual transferred bytes. A blank gain indicates the strict model cannot fit that path. The model does not allow borrowing from the decoded queue.

At 8 MiB/s the [cost sweep](bounds.csv) gives a minimum of 11.69–16.08 MiB extra for Sintel. Changing bin width and phase gave 13.91–14.13 MiB at 46 ms/MiB. One quarter-second placement failed the strict check by 2.48 ms. Even the successful Tears of Steel pair shows up to 9 ms of excess at finer resolution, a warning about interpreting single-digit milliseconds. [Resolution sweep](resolution.csv)

## Why the TCP path matters

The measured XBE's HTTP object executable sections matched the lab's control2 object. Its above-normal worker reads up to 32 KiB at a time whenever room returns. Once full, a larger greedy ring can process as many new bytes during the peak as the original one. Scheduling can help only to the extent that inventory actually decreases during the difficult interval or the CPU cost per byte falls. The larger tier is reevaluated when reconnecting. With at most 64 MiB remaining the test worker selects 2 MiB. MP4 sample offsets reach that threshold near 592.2 s on B3 and 859.5 s on S3. An existing connection does not shrink at those times.

XODK 0.1.16 Beta sets TCP_MSS to 1,432 and TCP_WND to 45 segments in `src/network/lwip_port/include/lwipopts.h`. The 64,440-byte maximum window represents only 15.36 ms at 4 MiB/s. In XODK's lwIP sources, `api/sockets.c` drains queued pbufs before calling netconn_tcp_recvd. `core/tcp.c` and `include/lwip/opt.h` show a default immediate window-update threshold of 5,728 bytes. Pausing the reader allows outstanding packets and driver processing to continue until backpressure takes effect. Resuming can require window updates and scheduling. A server write completion does not prove console receipt. The measured 11 ms maximum demux call and completed HTTP response in both runs do not give packet timings or rule out short stalls.

## Hardware falsification

Compare the existing 2 MiB control with batch2 first, then control12 and a paced 12 MiB arm. Use the same verified input, full source sequence, title settings and predeclared movie gates. Keep decoded targets constant in a separate arm only if memory permits. Sample cumulative bytes received, consumed, consumer wait duration, minimum and current occupancy, tier, time under the cap and range restarts into a bounded in-memory trace. Correlate with presentation PTS at close. No continuous polling. Test before the fill horizon as well as a cold seek into the peak.

If the new ring is full at both ends of a problem interval, a prefill explanation predicts little gain there. If it drains 10 MiB more than the matched control, look for roughly 460 ms of displaced work at the central assumption. Include the preceding fill interval and every later interval to detect moved stalls. A materially smaller effect or new earlier shortages invalidate this planning assumption. Preserve all original eligibility, cancellation and fallback guards.

## Reproduction

Use Python 3.11 or later in the kit directory. The first two commands need no media, SDK, network or hardware. The optional third rebuilds the compact inputs from private traces and verified files using the existing Omega playback lab's `lan/timing.py`, `movies/movies.csv` and `pacing/pacing.csv`. It cross-checks every complete B3 and S3 second against the previous LAN timing CSV. Outputs must be new directories.

~~~sh
python -B model.py new-results
python -B test-model.py
python -B extract.py LAB PRIVATE_TRACES PRIVATE_MP4 new-inputs
python -B model.py new-replay --input new-inputs
~~~

The tests enumerate 200 short all-interval cases and 160 one- or two-bin outage placements against independent exhaustive solutions. The chart identifiers B3, S3 and T3 refer to the Blender Foundation films credited in the playback lab's `movies/CREDITS.txt`. This kit includes numeric summaries and GPL-2.0-or-later tools. It contains no movies, console logs, SDK or binaries.
