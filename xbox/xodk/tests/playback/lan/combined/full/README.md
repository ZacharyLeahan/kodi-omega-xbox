# A complete 720p30 Q5 Bunny over the LAN

**The measured combination passed the entire movie once.** The direct HTTP source is the original 383,328,970-byte Q5 file at 1280×720p30 with stereo AAC. No content changes, frame skipping or resolution adjustments. The same regular-kernel 128 MiB console received a complete byte range and reached natural idle. No periodic application queries during playback. [Control](../../../movies/movies.csv), [candidate receipt](movies.csv), [cadence comparison](deadlines.csv) and [stress windows](stress.csv).

| Measurement | Earlier `f9ca3be1` | Combined `dc2881a7` |
| --- | ---: | ---: |
| Ordered timestamps | 19,037 | 19,037 |
| Intervals outside the intended two refreshes | 5 | 0 |
| Worst five-second source window | 29.703 fps | 30.000 fps |
| Total elapsed playback | 634.632 s | 634.580 s |
| CPU busy | 71.97% | 69.43% |
| Minimum sampled free memory | 24.86 MiB | 25.62 MiB |
| First scan estimate | 884 ms | 843 ms |
| Dry queue events | 21 | 0 |
| Missing mixer frames | 3,072 (64 ms) | 0 of 30,438,400 checked |
| Device underruns and drops | 0 | 0 |
| p95 absolute estimated sync offset | 32.78 ms | 38.20 ms |

All 19,036 observed holds were 33.33 ms on the candidate. The full CPU was occupied from 542.6 through 547.6 and at the 599.6 s bitrate peak. No safety margin can be assumed. The combination changes the token reader, receive scheduler and checksum together. It also drew 14,332 instead of 13,782 pictures directly. No attribution to a single object or the SDK follows.

## Independent HDMI checks

Three 25 s recordings started at requested times 417, 540 and 584 s. The middle excerpt includes the earlier cadence failure. [Every captured sample](hdmi.csv) was readable, no missing or reversed IDs, and all 2,247 fully observed interior intervals matched their corresponding GPU records. [Label-based sound analysis](clocks.csv) matched 144 of 147 windows with 0.25 to 1.12 ms of progress change per excerpt. Median apparent picture lead was 62.25 to 62.92 ms including the receiver. [Independent image correlation](excerpts.csv) estimated 64 ms. No HDMI clock discontinuities were observed. Neither method calibrates absolute output delay.

## Reproduction and limits

Use [the combined recipe](../README.md). Grade the original file with [grade.py](../../../movies/grade.py), the two receipts with [field.py](../../../charts/field.py) and the three clips with [excerpts.py](../../../movies/excerpts.py), [pairdigits.py](../../../labels/pairdigits.py) and [clockmatch.py](../../../labels/clockmatch.py). Compare the hashes first. Empty intervals.csv data means there are no phase deviations. [accept.py](../../../movies/accept.py) still reports unverified production criteria including calibrated A/V and feature soak. This regular-kernel measurement is stronger than a stress-window test. Other files and the clean build require their own evidence.
