# H.264 reference prefetch before coefficient decoding

This experimental Xbox title compares six prefetch schedules on an identical prefix of compressed video. The test changes neither the motion vectors nor the reconstruction algorithm. It is a decoder timing test. Do not include its runner or global selectors in an ordinary player.

## Rationale

[Han Chen's 2003 Princeton thesis, chapter 3, pp. 51–53](https://www.cs.princeton.edu/techreports/2003/675.pdf#page=65) moves MPEG-2 reference requests ahead of coefficient processing. [Table 3.5](https://www.cs.princeton.edu/techreports/2003/675.pdf#page=67) reports a change from 35.13 to 39.96 fps. Motion compensation took less time and variable-length decoding took more. That experiment already used a block-interleaved reference layout that places 64 pixels on two 32-byte lines. A linear Xbox Y plane at pitch 1,408 requires at least eight lines for an 8×8 block. H.264 also needs its prediction before adding residuals. Its skipped blocks have no coefficient-decoding window.

The prior 1,408-byte pitch Xbox tests in `xbox/xodk/tests/playback/p3/assembly` found little benefit in changing literal prefetch offsets. Whole-block result caching had only two hits in 208,429 lookups. This experiment changes the point at which hints are issued and can suppress an overlapping column of cache lines using just one neighbor. It keeps no copied reference data.

## Timing and address selection

FFmpeg n9.1 resolves both lists before calling `write_back_motion`. The generated [CABAC](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_cabac.c) and [CAVLC](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_cavlc.c) variants insert [XB_INTER](early.h) immediately before that call, ahead of coded-block-pattern parsing and residual decoding. [Skipped macroblocks](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mvpred.h) use a separate hook after P-skip or B-direct prediction. In the old [motion-compensation order](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mc_template.c), list 0 hints are issued shortly before reconstruction and list 1 hints after reconstruction. The old Xbox schedule extrapolates by 40 luma and 36 chroma pixels. All six selectors keep destination prefetch unchanged.

| Mask | Name | Motion reference schedule |
| ---: | --- | --- |
| 0 | old | Original late Xbox source hints |
| 1 | quiet | No motion source hints |
| 2 | early_y | First eight Y rows of the actual top-left prediction |
| 3 | early_all | Full central prediction rectangle on Y, U and V |
| 4 | early_unique | Same as 3, suppress first column if it was the previous block's last column |
| 5 | hybrid | Keep 0 and add 2 for coded inter blocks only |

[early.c](early.c) accepts progressive 1280×720 8-bit 4:2:0 in a single-worker decoder with 1,408/704/704 byte strides and 32-byte aligned planes. It takes the top-left partition of a 16×16, 16×8, 8×16 or eligible 8×8 macroblock and visits each active prediction direction. The checks cover macroblock position, selected list, reference count and index, complete frame state, missing or invalid parent, planes, alignment and pitch. The integer luma position is the macroblock origin plus the signed quarter-pixel motion component rounded down. Chroma uses half that position rounded down. Only central visible samples generate new pointers. A row that crosses a cache line gets two hints. Out-of-range rectangles, unsupported small subpartitions and fields generate no early hints. FFmpeg retains its normal edge and error handling. The old source hints remain unchanged for controls 0 and 5.

Mode 4 compares the immediately preceding 16×16 block on the left, in the same slice, direction, reference index and source row. Each plane checks its own 32-byte line. Suppression is advisory, so eviction remains safe. An early draft rounded the last chroma position in the wrong order for odd luma origins. At x=49 the previous central chroma samples span 24–31. A following x=64 starts on sample 32 and must issue a new hint. The expanded test rejected the draft on this case. The archived code computes the chroma origin first and passed.

## Checks and cost

[check.c](check.c) ran 65,536 deterministic i686 cases against the actual target helper and [tail dispatcher](choose.S). A separate build of the same source records every hinted address. The independent oracle enumerates visible sample addresses and compares the exact multiset of 32-byte lines. The suite includes both lists, negative and oversized references, malformed geometry, field flags, signed motion extremes, slice boundaries, the last valid row and column, crossing lines, duplicate and nonduplicate chroma. 14,233 cases issued hints. The other cases covered ineligibility, out-of-frame rectangles, inactive modes and complete suppression. These synthetic tests focus on the helper. They do not establish robustness of the complete decoder on arbitrary broken files.

The [host decoder results](results.csv) compare every selector against stock n9.1 on visible Y, U and V rows. There are 3,480 checked frames per selector across six fixtures and two modes. Fast sets the existing FAST flag and disables the loop filter. Normal leaves those settings at defaults. Comparisons hold the mode fixed. No timing claim is based on desktop speed. An additional [ordinary host allocation check](guarded.csv) observed zero early hints and unchanged pixels outside the selected geometry.

| Fast host fixture | Output frames | Full YUV hints | With overlap check | Hints omitted |
| --- | ---: | ---: | ---: | ---: |
| Moving High | 480 | 72,815,816 | 32,006,840 | 56.04% |
| Big Buck Bunny | 480 | 98,039,784 | 42,575,464 | 56.57% |
| Baseline CAVLC | 480 | 47,832,928 | 20,364,592 | 57.43% |

These are issued source hint counts, including hints for lines already present. They do not directly measure memory transactions. The [footprint model](model.c) captures actual prediction coordinates, reference addresses, old and early hints during host decoding. It approximates a 16 KiB four-way LRU data cache with 32-byte lines. The [96-frame replay](footprint.csv) counts modeled reference reads without an immediately resident line in `read_cold`, new line insertions in the other `*_cold` columns, and inserted hints consumed by a later prediction before eviction in `*_used`. All hints fill instantly. The replay uses the host control bank's plane placements, approximates interpolation footprints and destination writes, and omits other data, actual replacement policy, write combining, issue limits, preemption, page translation and latency. It can favor early hints that arrive too late on the CPU.

On a 733⅓ MHz CPU the gross budgets are about 8,488 cycles per 16×16 block at 720p24 and 8,148 at 720p25, including everything else in the player. The historical difficult packet windows needed about 1,792 and 852 fewer decoder cycles per block respectively, even before rendering or audio. The measured candidate must recover the costs of its own address checks, hints and extra cache pressure. The target [object identities](code.csv) include a 2,108-byte helper with 64 static PREFETCHT0 sites. A fresh build reproduced all six executable sections. COFF timestamps and debug paths may change the full object hashes.

## Build and host replay

Use Windows x64 with x86 execution support, Python 3.11+, LLVM for Windows 21.1.8 and XODK 0.1.16-BETA. Follow the existing `xbox/xodk/player/pentium3-trial` through cache.py, then its entropy kit through fastcache. Set `FFMPEG_REF` to the configured Xbox n9.1 tree, `XODK_SDK` to the SDK with include/, and `LLVM_BIN` to the LLVM tools. Retain the compiled h264_cavlc.o in the configured tree for the symbol check. [sources.sha256](sources.sha256) pins the LF-normalized source inputs. Choose a fresh output folder.

~~~powershell
$work = (Resolve-Path ../scratch).Path
$entropy = (Resolve-Path ../scratch/entropy).Path
python -B make.py --out ./x86 --entropy $entropy --prefetch "$work/prefetch" --native "$work/cache.o"
~~~

For full decoder tests set `FFMPEG_HOST` to the separate MinGW64 n9.1 static host tree used in the layout experiment and `MINGW_BIN` to the directory containing gcc.exe and g++.exe. Use the generated 1,408-byte control bank. Supply progressive 1280×720 H.264 MP4 inputs. The three additional local tests are four-second x264 testsrc2 clips with five slices, temporal direct preference and weighted B prediction disabled respectively. They can be generated with the Spatial experiment's stress command. Omit `--short` to use only the supplied main clips. The archive verifier needs only Python.

~~~powershell
$layout = (Resolve-Path ../layout).Path
python -B make.py --out ./host --entropy $entropy --prefetch "$work/prefetch" --layout $layout --control "$layout/out/control" --host h2420.mp4 bunny24.mp4 b2420.mp4 --short slices.mp4 temporal.mp4 plain.mp4 --model
python -B guard.py ./host h2420.mp4 b2420.mp4 --out ./guard-check.csv
python -B verify.py
~~~

## Xbox runner

Use a fresh uSmooth CPU test stage. Apply the existing film counters, record and decode-only patches in `xbox/xodk/tests/playback/p3/methods.md`, then [runner.patch](runner.patch) with the same stage prefix. Rebuild all header consumers and keep the HTTP file wrappers, stream reader and file factory from a compatible stage. Replace the standalone fastcache.o and cache.o inputs with x86/objects.rsp before the static FFmpeg archive. The early CAVLC object supplies both VLC initialization and block decoding. Leave the other kernels fixed. Never enable the unrelated Spatial and Pair objects in this sweep.

Use an isolated title with the regular kernel, profiling off, and record exact XBE and unstripped EXE identities. The private revision 2 build was XBE `a6710e79951b451e8b131e64e67bf6c63cd373bdc170db8c866e951fbced206c`, EXE `3b863eacaf01b2fe8a61d331eb7293bfac8fb5545c2b7c2c7603e0be18a14aa5`. Keep any measurements from the first draft separate.

1. Write `check 115 1 012345` to the isolated title's run.txt. Start a 720p Fast stream. The check computes a rolling 32-bit signature over all visible rows. Allow it to finish. Save the last six yt-res.log rows and the matching h264.bin before the next run. A signature covers only the selected prefix.
2. Write `timed 1100 0 012345543210` to run.txt. Run each input separately and allow automatic completion. The title retains the same packets for all passes, recreates each decoder, uses rotating CPU reference placements and logs the same 1,408-byte pitch. It permits up to 14,400 markers, including each drain. Signatures are disabled in timed passes. No playback clock, audio or display is exercised. A second order such as `345012210543` rotates the starting point.
3. Use [collect.py](collect.py) on each pair of logs or use an equivalent sanitized JSON beside the matching binary. Change the source argument for 25 fps.

~~~powershell
python -B collect.py Y72024fast 012345 ./check/yt-res.log ./check/h264.bin --checked --out ./check24.json
python -B collect.py Y72024fast 012345543210 ./time/yt-res.log ./time/h264.bin --out ./time24.json
python -B score.py --out ./audit ./check24.json ./time24.json
~~~

[score.py](score.py) verifies selection, output count, unchanged filter mode, reference allocator, packet and decoded timestamps, signatures when enabled, and the compressed SHA-256. The digest covers little-endian 32-bit extradata length, extradata, then each packet's 64-bit PTS, 32-bit length and payload. Pass totals include final drain. Windows exclude it and classify delayed output by PTS. Do not pool different compressed hashes or count a timed pass as proof of presentation. Any improvement still needs isolated standalone confirmation followed by clean regular-kernel playback on hardware.

## Attribution

The scheduling idea is credited to [Han Chen, Princeton, 2003](https://www.cs.princeton.edu/techreports/2003/675.pdf#page=65). The implementation uses the FFmpeg n9.1 sources linked above and [h264_mb.c](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mb.c), by Michael Niedermayer and FFmpeg contributors. Preserve those original LGPL-2.1-or-later notices and the SPDX headers on the new files. The runner changes Omega GPL-2.0-or-later test code. [Big Buck Bunny](https://peach.blender.org/) is © Blender Foundation under CC BY 3.0. The test excerpt was scaled, converted to 24 fps, recompressed and stripped of audio. This kit includes no footage, SDK binaries, or playback URLs.
