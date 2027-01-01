# MPEG-4 Part 2 IDCT experiment, host only

Keep the current Xbox FFmpeg MMX IDCT. No variant showed a convincing material benefit over matched controls. No deployment, console changes or new physical measurements were made for this experiment.

## Why investigate

The existing OXOS B3 peak profile has 735 of 6,011 CPU samples (12.23%) in ff_simple_idct_add_mmx and 89 (1.48%) in ff_simple_idct_put_mmx. These are sample PC shares in an older diagnostic build, with no conversion to hypothetical wall-clock milliseconds. The 500 Hz capture lasted 17.23 seconds. The add path contains eight different vertical transforms selected by zero tests on paired frequency rows. The first pair has its own special DC rounding. Changing this rounding or assuming that a DC-only transform uses a simple shift could change output.

| Local evidence | SHA-256 |
|---|---|
| overnight/oxB3peak.xprof | 66db09414cd775fc18b817d555aa2a6d8659834acad61d91468ed018315aa42c |
| overnight/diagLeanDiskRingMixApuClipUTC.exe | ffcd5e48fe1c90ae0a07fa6fddb5f8d799c7343c6c7070402d86319ab26bf7ab |
| libavcodec/x86/xbox_idct.asm | 25f3d5e55b96e838745ad58240f0ccc7faeaef44e448c28fbc77edc6cb87c576 |
| libavcodec/x86/xbox_idct.o | 1ec044bba309932f2cbc8c7049e8b471bc014f5b3c5eb7d09c6555c246ff923c |

## Coefficient census

The host MPEG-4 decoder records dequantized coefficients immediately before IDCT. It asserts natural-order simple 8-bit C dispatch, then explicitly maps each block to the Xbox MMX order with the Xbox permutation. Source time is determined by video packet PTS within the given half-open intervals. These are Simple Profile files without B-frame reordering. The six CPU-only windows cover 1,836 source frames and 18,938,548 actual IDCT calls. Output predictors came from the host C decoder. The synthetic and sampled comparisons below always use the actual MMX binary as the arithmetic reference.

| Film and source seconds | Frames | Add calls | DC-only add | All three optional row pairs present | Put calls | DC-only put |
|---|---:|---:|---:|---:|---:|---:|
| Big Buck Bunny 35-40 | 150 | 1,672,917 | 4.80% | 11.24% | 125,472 | 10.73% |
| Big Buck Bunny 424-438 | 420 | 3,200,506 | 8.60% | 18.64% | 820,296 | 43.94% |
| Big Buck Bunny 586-605 | 570 | 4,422,133 | 3.56% | 73.63% | 829,938 | 75.47% |
| Sintel 198-203 | 120 | 1,151,642 | 6.85% | 55.58% | 106,584 | 24.56% |
| Sintel 829-848 | 456 | 4,592,138 | 1.68% | 65.29% | 407,208 | 10.24% |
| Tears of Steel 468-473 | 120 | 978,352 | 12.65% | 5.28% | 631,362 | 29.54% |

These are local MPEG-4 Part 2 Q3 encodes of the Blender Foundation films. Exact file identities are in media.csv. counts.csv contains the detailed distribution. Mask bits represent any active coefficient in row groups 1/3, 2/6 and 5/7. All-three means at least one in each of those groups. The first row group 0/4 always executes. The flat case also accepts a nonzero vertical row 4 DC. Counts treat an all-zero input as DC-only. There were no all-zero inputs in these windows.

## Variants and checks

- **tail** tests the last row pair first. If active, it computes full transforms for the other two optional pairs unconditionally. A zero pair maps to exact zero after horizontal rounding. Otherwise it retains all four sparse vertical transforms. This removes three rarely selected vertical specializations.
- **flat** preserves the first horizontal shortcut and explicitly tests the other three pairs on put. With no other inputs it performs a single vertical butterfly for all columns, including the possible row 4 term. It writes the exact post-IDCT block and clamped pixels.
- **lean** uses residual memory operands for the signed saturated adds, preserving unsigned pixel clamping.
- **share** makes add and put use the same internal transform body via a local call and a four-byte scratch adjustment. It retains the standard public cdecl entries and the standalone transform.

All six combinations and the base passed. The 32-bit PE comparison links the unmodified Xbox MMX reference with renamed public symbols against the candidate i686 COFF object. Reference and reassembled baseline .text and .rdata bytes agree up to zero padding. Each test runs all 65,536 signed DC values, another 65,536 DC/row4 combinations, 65,536 single-coefficient blocks, and 65,536 dense, extreme or sparse blocks over all 16 paired-row masks. Each synthetic case checks add, put and standalone. Every 127th add and put call supplied a total of 149,128 movie samples, each tested on both add and put. The test checks signed block outputs, guard bytes, all destination rows, varying alignment, positive/negative pitch and empty x87 state. This is sampled bit-exact regression evidence. It is not an exhaustive proof over all possible inputs or a full-film A/B of any candidate.

## Timing and disposition

Ratios below are the median reference ticks divided by candidate ticks over 13 alternated pairs with identical sampled coefficient streams. Higher is faster. The C harness times a coefficient copy, call and repeatedly used destination. Correctness separately uses the saved predictors. Host timing includes noise, as demonstrated by the identical reassembly control. It cannot predict the Pentium III cache or store forwarding behavior. [timings.csv](timings.csv) preserves the summaries. Regeneration writes raw .ticks to private scratch.

| Candidate | Text bytes | B3 586 s combined | S3 829 s combined |
|---|---:|---:|---:|
| Reassembled control | 26,889 | 1.001 | 1.022 |
| Flat put | 27,113 | 0.990 | 0.974 |
| Lean add | 26,841 | 1.033 | 0.949 |
| Shared core | 18,094 | 0.988 | 1.035 |
| Tail first | 17,529 | 1.040 | 0.993 |
| Tail, flat, lean | 17,705 | 1.008 | 1.034 |
| Tail, lean, shared | 11,806 | 0.966 | 0.998 |

Flat put alone gave 1.144x for B3 put. Even if it transferred perfectly to a profile with the same 1.48% put sample share, the approximate CPU saving would only be 0.19%. None of the add variants materially outperformed the control across the demanding windows. A shared core remains an optional size experiment if a real CPU front-end bottleneck is measured. No replacement is recommended from these measurements.

A [second independent build and run](repeat.csv) produced an identical coefficient census and passed all seven comparisons. The combined tail/flat/lean path shifted from 1.008× to 1.058× in the Big Buck Bunny credits and from 1.034× to 0.954× in Sintel. The unmodified baseline itself moved. This is insufficient evidence to replace the Xbox implementation.

## Reproduction

See the [Part 2 host requirements](../vlc/README.md), [source inputs](../vlc/inputs.csv) and [OXOS study](../readahead/README.md#profiler-cost-and-interpretation). Set FFMPEG_REF, FFMPEG_HOST and NASM_EXE to the verified Xbox-configured n9.1 tree, matching configured host tree and assembler. Put MinGW-w64 GCC and LLVM 21 tools on PATH. Set MOVIE_FIXTURES to the folder containing the three Q3 files with the recorded names and SHA-256 values. Keep raw coefficients, generated NASM, executable images and per-variant samples in a fresh private working directory.

From the repository root in PowerShell run the following. Run with the original .xprof and matching unstripped executable only when regenerating the [add](eips.csv) and [put](eips-put.csv) symbol samples.

~~~powershell
$test = 'xbox/xodk/tests/playback'
$d = (New-Item -ItemType Directory 'xbox/build/idct-test' -ErrorAction Stop).FullName
$env:VLC_TEST = (Resolve-Path "$test/vlc").Path
Copy-Item -Path "$test/idct/*.py","$test/idct/*.c","$test/idct/*.inc" -Destination $d
$env:TEMP = $env:TMP = $d
# Optional, with $prof and $pe already set
# python -B "$env:VLC_TEST/eips.py" $prof $pe --symbol _ff_simple_idct_add_mmx > "$d/eips.csv"
# Optional, with $prof and $pe already set
# python -B "$env:VLC_TEST/eips.py" $prof $pe --symbol _ff_simple_idct_put_mmx > "$d/eips-put.csv"
python -B "$d/measure.py" build test
python -B "$d/build.py" base tail flat tail-flat-lean lean share tail-lean-share
python -B "$d/verify.py" prepare base tail flat tail-flat-lean lean share tail-lean-share
python -B "$d/results.py"
~~~

This lab uses the existing n9.1 FFmpeg tree and the restored FFmpeg MMX routine by Michael Niedermayer (2001, 2002), converted to x264asm syntax by James Darnley. Generated NASM files retain the original LGPL-2.1-or-later header. Local test and patch sources use the same license. The existing host.py and decode.c in the prior MPEG-4 lab are inputs and remain unchanged.
