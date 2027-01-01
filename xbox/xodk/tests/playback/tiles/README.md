# H.264 reference layout and overlapping half-pixel requests

**Keep the linear GPU surfaces and inline interpolation.** Cross-picture reuse is real. A cache that accepts the union of several earlier rectangles can serve about 36% of signed first-pass samples as complete rows. On these traces the extra stores, mask checks and replacement traffic make a sustained 5% decoder saving unlikely. The numbers below come from offline address replay and existing Xbox timings. No new kernel was timed on the console.

## Inputs

The [physical request recordings](../dispatch/report/traces.csv) came from probeCombo with the regular kernel, profiling off and 1408/704-byte pitches. The tracing mask records 115 picture allocations in each native 1280 by 720 prefix. Earlier [player measurements](../p3/assembly/README.md#same-pitch-confirmation-on-the-xbox) time separate passes on the same packets. The model checks all 120 entries in [the phase inventory](../dispatch/report/requests.csv). These are simple progressive 8-bit 4:2:0 fractional luma requests, widths 8 and 16, put and average. Integer motion, width 4, edge emulation and chroma are outside the trace.

| [Trace](report/shape.csv) | Requests | Source generations | Vertical pixels | Horizontal | Odd/odd | Two-pass |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Big Buck Bunny 24 | 222,381 | 57 | 68.88% | 11.62% | 10.02% | 9.48% |
| Inside the CPU 25 | 317,112 | 42 | 21.91% | 38.27% | 17.92% | 21.90% |

Coordinates identify absolute reference samples. Any shared entry would require an immutable completed reference, a distinct allocation generation, axis and location. Residuals, destination averages, weights and deblocking must never overwrite that entry. Preserve the original edge and unsupported paths. Three earlier generations overlap at peak in both traces. That sizes only the observed eligible live set. A real allocator may retain more.

## Chen-style storage and local scratch

[Line counts](report/lines.csv) use the exact union of six-tap source supports. At odd/odd phases this is a cross. Two-pass positions require the full expanded square. Each layout uses 32-byte lines. Chen's two halves of an 8 by 8 tile contain even and odd rows respectively. The ordinary tiles fill one line in row order.

| Layout | Cold lines per call 24 / 25 | After eight calls | Fully associative 128 KiB | Row fragments | Gross 128 KiB saving, MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linear | 22.67 / 30.80 | 10.75 / 12.03 | 8.66 / 10.09 | 18.16 / 18.44 | 0 / 0 |
| Chen | 14.11 / 19.72 | 10.76 / 12.87 | 7.49 / 8.94 | 43.47 / 61.73 | 8.32 / 11.64 |
| 8 by 4 | 12.70 / 17.31 | 9.90 / 11.24 | 7.31 / 8.75 | 43.47 / 61.73 | 9.61 / 13.61 |
| 16 by 2 | 14.40 / 22.48 | 9.54 / 11.34 | 7.54 / 9.33 | 27.17 / 43.19 | 7.99 / 7.69 |
| 4 by 8 | 12.67 / 16.78 | 10.69 / 12.74 | 7.33 / 8.62 | 76.59 / 100.43 | 9.49 / 14.90 |

A full second luma surface for every used reference costs 105.06 / 77.41 MB of active read plus write traffic per prefix. Building only the 8 by 4 tiles ever requested still costs 54.10 / 69.63 MB. Even the writes alone exceed the modeled savings. The direct surfaces would also need contiguous raster access for the existing display and reference paths. A scratch gather within each call fits in at most 441 active bytes, but writing and rereading every support once adds 128.47 / 223.37 MB of local traffic without reducing compulsory raster reads. Much of that scratch could stay in L1.

The supplementary models count the previous 32 eligible calls, fully associative 16 KiB and a hypothetical four-way 16 KiB cache with the recorded 11-line generation skew. The latter is sensitive to placement. A 1280-byte compact pitch changes the set model slightly and leaves the fully associative count unchanged. The 16-byte horizontal offset is another sensitivity case. None of these counts is a hardware miss counter.

## Overlap across requests

The earlier [locality analysis](../p3/assembly/locality.csv) compared individual pixels and origin-matched 4 by 4 tiles. We reproduced the exact pixel counts for both interpolation orders. Here a shifted request can hit even when several earlier calls supplied different parts of its row. The mixed schedule retains the [existing within-call sharing](../p3/assembly/source/strip.md) at phases 6 and 14. It also retains the fused vertical second predictor at phases 9 and 11. Only savings beyond that sharing enter the mixed comparison.

| [Signed mixed cache](report/coverage.csv) | 24 | 25 |
| --- | ---: | ---: |
| First-pass samples | 51,089,936 | 94,845,264 |
| Ideal sample reuse | 38.97% | 44.58% |
| Whole rows | 35.60% | 36.96% |
| Runs of four or more complete rows | 35.09% | 36.48% |
| Entire first-pass rectangles | 29.16% | 31.47% |
| Gross hot cost scale for whole rows | 1.64% | 2.89% |
| Gross dispersed cost scale for whole rows | 4.87% | 8.44% |

A signed row cache needs 11.75 MB for three generations, two 16-bit planes and bitmaps. The six-tap coefficients 1, −5, 20, 20, −5, 1 span −2,550 through 10,710 on byte input. Fixed-width exact packing therefore needs 14 bits even after biasing. This saves only one eighth of the payload and requires unpacking. Clipping to a byte works for finished axial predictors. A diagonal filter needs the unrounded signed values.

The [logical byte ledger](report/coverage.csv) charges one payload access per sample, bitmap checks and updates, clears, integer samples for quarter blending and five extra source rows at each vertical restart. It credits diagonal entries for displacing existing signed scratch. The mixed row cache still adds 109.98 / 157.05 MB per prefix. The quad and octet columns count complete four- and eight-sample chunks measured from the new request origin. A partial tail contributes only to the pixel and complete-row models.

## Compact and selective variants

An [eight-wide validity strip](report/strips.csv) uses one bit for eight consecutive columns at one y for vertical prediction. For horizontal prediction it uses eight rows at one x. Misses store only fully contained groups using the current filter result. Hits require complete coverage of every touched group. This serves shifted overlaps without speculative filtering. Group size one agrees exactly with the full-rectangle control. The best axis changes across titles.

| Admission | 24 vertical hit samples | 25 horizontal hit samples | Extra logical MB | Gross hot cost scale |
| --- | ---: | ---: | ---: | ---: |
| All | 31.15% | 20.59% | 29.64 / 29.28 | 0.96% / 0.80% |
| Allocation age at most three | 30.67% | 19.81% | 28.03 / 25.41 | 0.95% / 0.77% |
| First generation after reference | 19.64% | 11.91% | 14.10 / 11.50 | 0.61% / 0.46% |
| Put only | 18.24% | 19.13% | 26.03 / 28.82 | 0.56% / 0.74% |
| Pure half-pixel put only | 4.99% | 6.43% | 10.16 / 10.10 | 0.15% / 0.25% |

The masks cost 14,720 / 14,400 bytes per reference, in addition to the 921,600-byte clipped plane. The all-admit policy would need to save 15.01 / 22.47 cycles per reused sample for a 5% overall reduction before maintenance. Storing each complete quarter phase separately cuts direct-axis full-rectangle reuse to 3.05 / 2.27 million samples on the selected axes.

[Canonical clipped tiles](report/tiles.csv) trade validity checks for extra filtering. Each miss fills a whole aligned tile with legal tap centers. Capacity zero denotes a persistent byte-validity map. Finite payloads use direct-mapped slots and four-byte generation tags. At 128 KiB the 16 by 8 variant computes **5.21 / 11.69 million more samples** than the inline path on the selected axes. Even 512 KiB still increases work. A persistent map avoids those capacity losses but adds 46.50 / 47.86 MB of logical transfers.

## Timing sensitivity and decision

The percentages multiply saved samples by the measured [Xbox axial filter cycles](../p3/assembly/cycles.csv) for each side length and put or average operation. Direct phases use their own measurements. Combined positions use phase 2 for H and 8 for V. The aligned hot and dispersed cases use alignments 0 and −1. Divide by 733 MHz and the [mask 1 times](../p3/assembly/runs.csv) of 4,532 / 5,383 ms for mixed order, or mask 0 for the older vertical-first order. This deliberately generous comparison assigns full isolated filter cost even when work is fused and gives each hit zero cost. It estimates scale only. These microbenchmarks came from separate passes.

The [128 KiB line replay](report/pressure.csv) includes original pixels, mask clears, derived samples, write allocation and a final dirty drain. It omits competing decoder data, register work and prefetch. Traffic is MB per recorded prefix. Do not add it to the separate logical byte ledger.

| Scenario | 24 | 25 |
| --- | ---: | ---: |
| Raster sources alone | 61.65 | 102.38 |
| Signed mixed row cache | 299.51 | 526.66 |
| Subtract every allocation fill | 213.66 | 378.51 |
| Future-known admission, no metadata | 156.51 | 317.92 |
| Clipped H and V planes | 225.35 | 354.94 |

For the 25 fps dispersed signed comparison, 185 ms remain above the 5% target. That margin would require 2.29 GB/s of additional traffic service if serialized, or 1.49 GB/s even after subtracting every allocation fill. A reverse pass can suppress stores whose rows are never read later. That future-known case requires information unavailable during streaming and still adds 215.54 MB. Combining clipped H and V planes gives a 5.41% gross dispersed scale at 25 fps, leaving only 22 ms for 252.56 MB of extra traffic, bit tests and blending. Actual overlap with arithmetic is unknown. These results argue against spending an Xbox trial on this design. The hardware ceiling remains open.

## Reproduction and credit

Run from this folder with Python 3.11 or later. The last two checks also require a C++17 g++ toolchain on a little-endian host. Each output must be new and outside the input and source trees.

    python -B check.py
    python -B check.py --exercise $freshSynthetic
    python -B study.py $traceFolder $freshReplay

The first checks 216 archived rows. The second independently constructs tap sets for 303 synthetic requests, including shifted overlaps, edge-adjacent calls and generation changes. The third requires the private match24.requests, match25.requests, probeCombo.exe and probeCombo.xbe. It verifies their hashes, compiles only the host model, then compares the generated reports. It never launches either probe or reads media files.

The geometry follows FFmpeg's H.264 interpolation and Omega's [fusion](../../../player/pentium3-trial/fusion.md) and [trace format](../p3/assembly/source/requests.h). The signed overlap control follows [locality.cpp](../p3/assembly/source/locality.cpp). The interleaved layout adapts [Han Chen's MPEG-2 work](https://www.cs.princeton.edu/techreports/2003/675.pdf) as in the [Part 2 study](../mvearly/RESULTS.md). These GPL-2.0-or-later offline tools change no FFmpeg, SDK or player files.
