# Physical LAN timing and worker selection

## Measurements

The full LB3/NB3 and LS3/NS3 pairs use the same instrumented XBE and byte-identical inputs within each pair. timing.py validates the complete raw event traces against the saved hashes, recomputes the media hashes, checks the presentation sequence and uses the actual MP4 video offsets. Source windows run from the first included presentation to the next boundary presentation. Bytes include interleaved data between those video samples. The span of the full movie omits bytes before the first video sample and after the last video sample starts.

| Full movie | Local vs LAN CPU time between first and last draw | Added scanout time on LAN | Added delay against software clock | Missing mixer output | APU underruns |
| --- | --- | --- | --- | --- | --- |
| Big Buck Bunny Q3, 1280×720 at 30 fps | 462.945 vs 495.236 s | 7.317 s | 7.328 s | 352,256 samples at 48 kHz, 7.339 s | 0 |
| Sintel Q3, 1280×546 at 24 fps | 474.091 vs 507.822 s | 0.633 s | 0.659 s | 30,720 samples at 48 kHz, 0.640 s | 0 |

CPU time is elapsed minus idle across the whole console between draw records. Scanout is the difference between matched first and last CRTC presentation spans at nominal 60 Hz. The interpolated playback clock is an estimate, with no direct HDMI audio timestamp. The watch counters give exact mixer shortages over the monitored span only. They exclude the normal final tail. Local runs had no missing samples. Dry application queue transitions (979 and 247) are different from mixer short reads (344 and 30). The APU did keep consuming its hardware buffers.

| Matched source window | MiB | Local idle | LAN idle | Added CPU | Extra VBlanks |
| --- | ---: | ---: | ---: | ---: | ---: |
| B3 420–452 s | 37.035 | 5.813 s | 4.561 s | 1.662 s | 24 |
| B3 539–570 s | 102.748 | 0.701 s | 0.079 s | 4.392 s | 227 |
| B3 582–608 s | 86.656 | 1.228 s | 0.489 s | 3.866 s | 188 |
| S3 840–875 s | 131.877 | 6.227 s | 0.387 s | 6.435 s | 36 |

The three B3 windows account for all 439 net added refreshes. The S3 window accounts for 36 of 38. The near equality to the movie-level measured mixer shortage supports localized clock stalls. There is no per-window mixer counter in these files. Individual elapsed differences should not be labeled measured silence.

Both network files reached the server's complete write, with one small transaction on each side and no recorded mid-stream range reconnect. For B3 the full write finished 637.351 s after the host issued play. The measured console open-to-end span was 642.675 s. For S3 the analogous numbers were 881.524 and 889.375 s. Server timestamps are printed only after a request ends, so they cannot identify an individual TCP stall, the number of bytes in flight or a precise prefetch lead. Desktop and console clocks have independent origins.

MAXREAD is the longest timed av_read_frame call, including demux and the foreground read path. It was 11 ms over 48,785 calls in NB3 and 11 ms over 62,939 in NS3. There is no per-recv timing. The extra B3 demux wall time was 6.218 s and video decode wall time rose 22.329 s, but worker and stack preemption can fall inside either. Do not add those intervals to console CPU time. On both hard 19-second B3 windows the console spent zero measured time idle on LAN. The plausible gain is reducing concurrent receive work or moving it earlier. The evidence does not point to a long synchronous demux stall as the dominant issue.

## Selection

1. Compare the existing control2 with batch2. This keeps the 2 MiB compressed ring and the existing limits. Read scanout intervals, deficit at the mixer, MAXREAD and seek delay first. A positive result merits drain2 to isolate deliberate 2 ms coalescing from the shared normal-priority receive/wake changes. Host counts measure calls only. lwIP still performs per-packet work and TCP checks.
2. Compare control12, batch12 and pulse12 if a larger tier is warranted. In particular S3 at 848–867 s spent 2.872 s idle locally and incurred 3.385 s added CPU on LAN. Shaving about 15% off that added cost could cover the difference. B3 at 543.033–562.033 s used all 19.000 s locally and 22.318 s on LAN. Even a perfectly full extra 10 MiB prefetch would move only about 0.46 s of that CPU cost out of the window in the constant-cost model.
3. Keep spare separate. Lowest priority can defer too much work and then stall at the low watermark. Treat 20 MiB as a sensitivity test. The worker tier can downgrade when a new range has at most 64 MiB left or free memory does not exceed its threshold. The 91% B3 seek in gateNB3peak started at byte 499,931,719 with about 103 MiB remaining, so the range size alone permits the larger tiers.
4. Check LIMIT, PRE, HIGH, MAXQUEUED and KIBMIN in every run. NB3 had an 18-picture limit and a maximum observed queued 469.3 ms of software audio. NS3 had 22 and 768 ms. The initial queue limit uses half the remaining RAM. Assuming equal other allocations, increasing the worker from 2 to 12 MiB could lower B3's high-water target by 100–133 ms and S3's by 167–208 ms. See sensitivity.csv for modeled limits. Neither the ring occupancy nor the timestamp of maximum mixer fill is logged.

## Reproduction

Run from the kit directory. Use a new output folder. PRIVATE holds paired full trace receipts, raw markers and lan.log from the media server. Each server line gives the Unix completion time in seconds, source filename, first and last byte inclusive, and remaining unwritten bytes. The first two arguments point at local evidence and the supplied encodes. The timing script is specialized to these complete, non-seeking, progressive MP4 captures. It reads no live services.

~~~sh
python -B timing.py --evidence PRIVATE --media MOVIES --out ANALYSIS
python -B sensitivity.py ANALYSIS
~~~

The second script assumes each additional MiB in a fully primed larger ring can be moved to earlier idle CPU time, at the same added CPU cost per MiB as the measured window. Simulated remaining busy excess and possible high-water loss are separate estimates. Actual queue occupancy, workload stitching, tcpip_thread scheduling and AVIO buffering are unknown. Actual savings remain unmeasured. Physical release acceptance still requires the matched console runs.
