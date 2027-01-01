# H.264 spatial B-skip experiment

This optional decoder experiment shortens motion prediction for some skipped macroblocks in CABAC B pictures. It leaves the compressed bitstream, picture count, motion compensation, pixels, audio and loop-filter setting under the same controls as the reference. The default player does not include it.

## Why test this code

The earlier Omega OXOS packet analysis in `xbox/xodk/tests/playback/p3/sample-leaves.csv` attributed 464 of 8,011 B-packet instruction samples to cache filling. In the separate light profiler capture, the specialized cache fill, direct predictor, motion-list writeback and neighbor setup accounted for 173, 122, 70 and 54 of 4,455 samples. These functions also serve many other cases. Their combined cost is an upper bound on work that could be removed in those samples.

The historical decode-only controls had these difficult windows. Input numbers are zero-based and include both ends.

| Source | Input packets | Decoder time | Budget | Extra throughput needed before audio or rendering |
| --- | --- | ---: | ---: | ---: |
| 720p24 | 553–1016 | 23.415 s | 19.333 s | 21.1% |
| 720p25 | 648–1099 | 19.971 s | 18.080 s | 10.5% |

These are historical controls from the p3 assembly archive, recalculated from per-packet cycle counts. This experiment addresses one part of the deficit. Coverage and desktop correctness alone cannot establish a speedup on Xbox.

## How it works

[spatial.inc](spatial.inc) runs after FFmpeg clears the coefficient count for a skipped macroblock. The guard requires B-picture spatial direct prediction, frame geometry, one worker, two lists, and usable same-slice left and top neighbors. Both neighbors must carry reference zero for both lists at the adjacent partitions.

That gives two matching references in each list, so the predictor uses the componentwise median. When the two vectors agree, the third vector cannot affect the result. Otherwise the path requires a usable top-right neighbor and takes four signed 16-bit medians together with MMX-extension PMINSW and PMAXSW, then EMMS. A nonzero result also requires a compatible colocated macroblock. The original stationary-block and encoder-version rules still apply. SSE1 broadcasts both uniform 16×16 predictions to the slice and picture caches. Unsupported cases take FFmpeg's full predictor before any motion state is committed.

This skips redundant setup for eligible blocks. FFmpeg still reconstructs the complete predicted picture. CAVLC, P skips, temporal direct prediction, mixed field coding and unsupported neighbor layouts stay on the original paths. Pair, a separate optimization to the weighted predictor input, runs at another stage.

## Correctness evidence

[results.csv](results.csv) records 3,480 decoded frames across two modes and six inputs. Every row compares the stock host decoder, a traced reference, Spatial, a version that runs FFmpeg's predictor on every successful shortcut, and Spatial plus Pair. All visible Y, U and V row hashes matched within each mode. The traced decoders also matched the byte count and SHA-256 for 951,282,168 bytes of per-skip state including macroblock flags, active-list references, motion differences and motion vectors. The shadow version checked every accepted prediction against the original before committing the new writeback.

| Input | Frames per mode | B skips | Shortcut hits | Share |
| --- | ---: | ---: | ---: | ---: |
| Big Buck Bunny, 24 fps | 480 | 1,123,766 | 815,019 | 72.53% |
| Moving High | 480 | 719,066 | 522,040 | 72.60% |
| Baseline CAVLC | 480 | 0 | 0 | Inactive |
| Five slices | 100 | 165,777 | 111,369 | 67.18% |
| Temporal direct preference | 100 | 163,031 | 26,185 | 16.06% |
| No weighted B prediction | 100 | 164,484 | 137,955 | 83.87% |

Counts in the table apply to each of the two modes. Fast requests FFmpeg's FAST flag and skips the loop filter, a pre-existing quality tradeoff. Normal leaves these settings at their defaults. Comparisons use the same mode on both sides. The last three clips were generated with libx264, four references and a B pyramid. The temporal preference did produce some spatial blocks. Its encoder option alone does not identify a block's prediction mode. The hit percentages describe these host fixtures and cannot be transferred to live YouTube.

The separate [32-bit regression](check.c) ran 131,072 deterministic randomized calls with 70,065 accepted cases and 61,007 fallbacks. It compared mutable picture storage, current block cache entries and flags on success, checked picture storage on rejection, and verified x87 operation after MMX. With Windows Clang 21.1.8 the 1,144-byte helper matched the code at offset `0x6850` in the tested object. Its SHA-256 was `c3ca2732c9b9d33ef1edee339067fdab963b2919ba9aff825facf319353cc632`. [code.csv](code.csv) records the four original objects. Spatial added 1,200 bytes of executable code over the existing seven-register fast-cache build. Whole-object hashes can change with COFF timestamps and debug paths. An independent rebuild reproduced all 42,098 code bytes.

## Reproduce on Windows

Use Python 3.11+, x86 execution support, XODK 0.1.16-BETA, LLVM 21 for Windows and two separate FFmpeg n9.1 trees. The existing `xbox/xodk/player/pentium3-trial/entropy` recipe sets up `LLVM_BIN`, `XODK_SDK` and `FFMPEG_REF`. Run that recipe first, and point `$entropy` at its output containing fastcache.c, fastcache.o, mvfast.h and rows.h. [sources.sha256](sources.sha256) pins LF-normalized inputs. Use fresh empty output directories. The offline summary check needs Python only.

~~~powershell
python -B verify.py
$entropy = (Resolve-Path ../scratch/entropy).Path
python -B recipe.py --entropy $entropy --out ./target --native
~~~

The standalone candidate is `target/spatial.o`. Replace only fastcache.o in the existing optional decoder object list. Keep cache.o and the same fusion, weighted and other kernels. For a Pair-only control use fastcache.o and replace cache.o with pair.o. Link exactly one implementation of each entry point.

For complete host comparisons use the layout kit's static MinGW64 FFmpeg build and generated control. Set `FFMPEG_HOST` to that source tree and `MINGW_BIN` to the folder containing gcc.exe and g++.exe. Set `$pair` to Pair's generated directory containing h264_mb.c and its template. Supply your own progressive 1280×720 8-bit 4:2:0 MP4 files with at least 480 frames. Using only `--stress` also works. It generates three local clips with FFmpeg and libx264. Different encoders can produce different skips and hashes.

~~~powershell
$layout = (Resolve-Path ../layout).Path
$pair = (Resolve-Path ../pair/out).Path
$encoder = (Get-Command ffmpeg.exe).Source
python -B recipe.py --entropy $entropy --out ./host --layout $layout --control "$layout/out/control" --pair $pair --host ./bunny24.mp4 ./h2420.mp4 ./b2420.mp4 --stress $encoder
~~~

The host builds disable runtime SIMD dispatch for stock FFmpeg and simulate the layout's control allocator. This checks decoded content and motion state. The i686 check is the separate test of target helper bytes. Neither test models NV2A or Pentium III timing.

## Matched Xbox diagnostic

[runner.patch](runner.patch) applies to a dedicated uSmooth CPU stage after the film counters, record and decode-only patches documented in `xbox/xodk/tests/playback/p3/methods.md`. Apply it with the same directory prefix. It changes XboxMP4.h, so rebuild all consumers of that header and use a coherent network stack. This diagnostic must remain isolated from ordinary playback. It consumes `Q:\run.txt`, appends `Q:\yt-res.log`, and replaces `Q:\h264.bin` at the end of each stream. No installed files or dashboard settings are needed.

Use [dispatch.py](dispatch.py) to prepare the four binary kernels. Set `$cache` to the existing cache.o. The tool verifies the external symbol sets, checks that relabeling preserves the instruction bytes, and tests the [assembly selectors](choose.S) with 65,536 combinations of two-argument i686 stubs.

~~~powershell
python -B dispatch.py --out ./sweep --fastcache "$entropy/fastcache.o" --spatial ./target/spatial.o --cache $cache --pair "$pair/pair.o"
~~~

In the isolated title link the contents of sweep/objects.rsp in place of both standalone CABAC and macroblock objects. Keep all other decoder objects fixed. The selections are 0 for control, 1 for Spatial, 2 for Pair, and 3 for both. Each uses the same tail dispatch and an independent decoder context against the same in-memory prefix. The diagnostic uses CPU reference pitches of 1,344 and 672 bytes and rotates the reference offset. The portable patch also tightens the unused draw-marker guard to the one reserved slot. The original private probe cannot reach that draw path because its decode-only loop returns before rendering.

1. Run each 720p source in Fast mode. For a separate pixel check, write `check 64 1 0123` as the single line of run.txt, then start the stream. This checks a rolling 32-bit signature of all visible planes on that prefix. Increase the prefix for broader verification. Never benchmark with that flag on.
2. For timing use `timed 1100 0 01233210`. The balanced order tests each variant twice in reverse sequence. A second sweep `timed 1100 0 23011032` rotates the starting point. Allow each run to finish naturally. The total is limited to 12,800 records including one drain per pass and a 14 MiB compressed prefix cap. Preserve the exact XBE and unstripped EXE hashes. Collect the two logs after each run before starting another.
3. Use [collect.py](collect.py) on each matching pair of logs or provide existing compatible JSON and binary pairs. The last log rows must belong to this stream. Add `--checked` for a pixel check. Change the source argument to `Y72025fast` for the second input.

~~~powershell
python -B collect.py Y72024fast 01233210 ./run24/yt-res.log ./run24/h264.bin --out ./run24.json
python -B score.py ./run24.json --out ./scores
~~~

The stream SHA-256 covers little-endian 32-bit codec extradata length, extradata, then the 64-bit PTS, 32-bit size and compressed payload of every input packet. Hashing occurs before timing. The eight logged words reconstruct the digest in little-endian order. [score.py](score.py) checks each pass against the first, maps delayed output types to input PTS, checks dispatch, drain, surfaces and wall time, and excludes signature passes from the timing table. Use `--legacy` only for historical p3 traces, which have PTS and byte sizes without a payload digest. Preserve differing stream hashes as separate results. A pass total includes the final drain. Packet windows exclude it and use the nominal 733⅓ MHz counter.

The timing loop excludes audio, graphics and buffering. Its wall and cycle readings include interruptions and the dispatch wrapper. Free memory is sampled at the end of each pass. For adoption, repeat the best combination in a standalone clean Release with normal playback, physical presentation evidence and no continuous polling.

## Attribution

The predictor and generated decoder derive from Michael Niedermayer and FFmpeg contributors' [H.264 motion prediction](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mvpred.h), [direct prediction](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_direct.c) and [CABAC decoder](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_cabac.c). Preserve the LGPL-2.1-or-later notices and original headers. The runner modifies Omega's GPL-2.0-or-later test source. See each helper's SPDX notice. The [Big Buck Bunny](https://peach.blender.org/) excerpt is © Blender Foundation, CC BY 3.0, with scaling, cadence conversion, recompression and audio removal. This kit contains source, hashes and counters only.
