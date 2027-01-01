# MPEG-4 motion locality and validation

**Recommendation.** Test the guarded early hints on the Xbox. Keep the reference surfaces raster-ordered. The archive control, off, smart, allmb and wave objects let the bench isolate hint overhead, coverage and issue timing. Coverage measures correspondence between line addresses. It cannot tell whether the processor accepted a hint, whether it arrived in time or whether the player became faster.

## Why the right edge

The single-threaded n9.1 host trace recorded 7,491,821 progressive P macroblock predictions, all 16x16, in 11 fixed Q3 windows. It found 7,293,234 complete visible predictors, of which 5,541,234 had residuals. The counts include U and V, plus interpolation neighbors. A previous scanline-order MB often consumed the left edge of a straddling predictor. At S198 a hint for the first pixel of each coded row covered 8.6% of recently unseen lines. Targeting the required rightmost pixel raised that to 86.1%. Hinting both endpoints reached 86.6%.

A line is called recently unseen here if no eligible visible predictor in the preceding eight macroblock positions of that frame requested it. This counts spatial reuse, with no claims about cache associativity or timing. The stock column counts an estimated FFmpeg hint on the same line within those eight earlier positions. The other columns count a same-MB early hint. The stock model omits out-of-visible estimates and edge-emulated predictors. Overlap is a fraction of recently unseen lines. Hints/MB counts actual target addresses averaged over complete visible predictors.

| Q3 input and seconds | Stock | Wave | Smart | All inter | Hints/MB smart | Hints/MB all inter |
|---|---:|---:|---:|---:|---:|---:|
| Big Buck Bunny 35-40 | 43.4% | 86.1% | 77.9% | 87.1% | 10.59 | 11.82 |
| Big Buck Bunny 433-438 | 33.4% | 62.8% | 55.0% | 80.8% | 11.00 | 15.42 |
| Big Buck Bunny 586-605 | 39.4% | 64.2% | 62.0% | 88.7% | 8.45 | 12.32 |
| Sintel 198-203 | 41.1% | 86.1% | 81.8% | 89.5% | 11.02 | 12.10 |
| Sintel 384-389 | 31.7% | 78.8% | 74.5% | 84.4% | 19.76 | 22.00 |
| Sintel 829-848 | 42.9% | 89.9% | 89.4% | 92.0% | 11.65 | 11.99 |
| Tears of Steel 468-473 | 12.6% | 73.6% | 69.6% | 75.1% | 26.04 | 28.08 |

The two credit sequences stress the entropy decoder heavily. They have little large displacement. The robot chase in Tears of Steel is a distinct workload. 73.8% of its visible motion references have a combined absolute horizontal and vertical displacement of at least 16 pixels. Ignoring the large-motion exception there reduces smart coverage from 69.6% to 42.7%. The smart gate itself uses eight pixels on either individual axis, a different threshold. Full and wave issue 32 hints for every eligible coded MB. Allmb can cover skip regions sooner, though the absence of residual work gives less time to hide a miss.

## Layout experiment

A raster line holds 32 horizontally adjacent samples. Chen's 8x8 interleaved block order puts all even rows in the first 32 bytes of each tile and odd rows in its second 32 bytes. An ordinary 8x8 tile puts rows 0-3 in the first line and 4-7 in the second. The model assumes separate, line-aligned planes, pitches divisible by 32 and the exact visible reference rectangles, including half-pel interpolation. It counts each distinct line once per macroblock, either cold or after accounting for the previous eight spatial positions. It also counts the contiguous row fragments a simple gather implementation would require.

| Window | Cold raster | Cold Chen | Cold tile | Raster after reuse | Chen after reuse | Tile after reuse | Raster rows | Tiled fragments |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B586 | 34.48 | 17.85 | 15.09 | 13.46 | 17.48 | 14.76 | 33.96 | 51.99 |
| S829 | 34.96 | 20.13 | 16.07 | 12.99 | 20.00 | 15.97 | 34.86 | 52.08 |
| S198 | 45.19 | 25.68 | 24.67 | 13.11 | 16.11 | 15.39 | 33.74 | 81.58 |
| S384 | 44.62 | 26.75 | 24.11 | 15.33 | 17.67 | 15.96 | 33.74 | 79.39 |
| T468 | 45.20 | 29.39 | 24.83 | 22.76 | 20.98 | 18.02 | 33.88 | 80.70 |

The sign is similar with a one-position lookback on B586 and S829. The T468 chase is the only tested window where tiling lowers the eight-position count. Ordinary tiles save about 4.74 lines per visible macroblock in that chase. Multiplying the measured difference by 32 bytes over the five-second window gives a scale of 6.95 MB/s. The interleaved layout yields 2.61 MB/s by the same calculation. Neither number is a measured memory bandwidth saving. A separate tiled shadow of 1280x572 4:2:0 at 24 fps would require a read and write of approximately 52.72 MB/s of active pixels before interpolation, padding and additional cache costs. The current direct GPU path consumes raster surfaces. A viable tiled redesign would need to change motion kernels and presentation without introducing that extra pass.

## Test evidence

- [Full traces of aggregate counters](lines.csv) and [normalized values](layout.csv) cover all 11 windows. Window labels use film initial and starting source seconds. B586, S829 and T593 each cover 19 seconds. Others cover five. The first four geometry columns after the name are width, height, motion calls and whole visible predictors. The companion check enumerates every sample for 1,600 independently generated records and agrees with all 36 C counters.
- Host test hooks replaced each hint with an address recorder, then compared it against the live reference pointers supplied to actual motion compensation. The [wave](audit-wave.csv), [smart](audit-smart.csv) and [allmb](audit-allmb.csv) traces checked 177,319,488, 75,825,424 and 98,588,080 addresses respectively. The independent line model reproduced each total and each per-window count.
- Four actual i686 builds of the coordinate and reference checks each passed 2,980,064 signed-vector and geometry cases. Extra checks covered invalid pitch, unsupported modes, stale callbacks, simulated decode errors, truncated or missing buffer owners, dislocated planes and independent or shared allocations. The 32-bit harness uses the target headers. Its frame callback is a test stub.
- The native n9.1 regression compared complete frame PTS, picture type, per-frame pixel Adler-32 and continuous active YUV SHA-256 to the unmodified decoder. [All 3,102 frames](matches.csv) matched for each variant, including the stock signed table and disabled control. This comprises 2,562 movie frames plus 540 synthetic frames spanning quantization extremes, all intra, B frames, partitioning, MPEG quantization, quarter-pel, interlacing and AC prediction. The host tests are scoped to these intervals and fixtures.
- The archived OXOS diagnostic XBE's matching PE has SHA-256 ffcd5e48fe1c90ae0a07fa6fddb5f8d799c7343c6c7070402d86319ab26bf7ab. The xprof hash is 66db09414cd775fc18b817d555aa2a6d8659834acad61d91468ed018315aa42c. The exact historical prefetch and motion PC samples can be regenerated with the signed VLC kit's eips.py and the respective symbols _ff_prefetch_mmxext and _ff_mpv_motion.
- [The object manifest](variants.json) records the source and COFF SHA-256 and static count of PREFETCHT0 instructions. Allmb has 64 static sites in its two mutually exclusive branches. Each MB issues at most 32 hints. The candidate paths have no additional static table or frame allocation. All hardware measurements must identify which object was actually linked.
