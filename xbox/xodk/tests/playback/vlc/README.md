# Signed MPEG-4 Part 2 coefficient lookup on Pentium III

This optional player experiment replaces one FFmpeg n9.1 object in an isolated Xbox build. It leaves the SDK and the FFmpeg source tree unchanged. The preferred variant is **vlc**. It is pure C and adds 128 KiB of static tables. Its signed 10-bit entries avoid decoding the coefficient sign and dequantized level separately. The 10 bits describe the lookahead window. Output remains 8-bit YUV420P.

## Why change this loop

In the matched Big Buck Bunny Q3 peak OXOS recorded 1,591 of 6,011 CPU samples in mpeg4_decode_block. The two busiest saved instruction pointers immediately follow loads of source bytes and an entry in the original VLC table. Their 212 and 181 samples are consistent with a load-dependent loop. Sampling alone cannot assign stall cycles to specific instructions. The source and lookup evidence are in [oxos-vlc.csv](oxos-vlc.csv).

A native FFmpeg reader counted 9,591,584 inter coefficients in the B3 sample starting at 598 seconds. The parser handled 61 frames to return 60 frames before 600 seconds. This includes the first frame at the stop boundary for the counters only.

| Inter coefficients | Count | Share |
| --- | ---: | ---: |
| Covered by the signed 10-bit lookup | 8,498,143 | 88.6% |
| Longer regular symbols | 737,561 | 7.7% |
| Escapes | 355,880 | 3.7% |

The host [meter](meter.csv) also found 438,249 empty inter blocks among 900,648. A non-coded block only needs its original last-index marker of -1. The specialized inter reader is called for coded blocks. The standard intra and reversible VLC paths stay in place in the preferred variant.

The linked baseline already selected the MMX simple IDCT when running MPEG-4 at normal resolution with automatic IDCT. It also had SSE block clearing and the Xbox half-pixel paths. Disassembly still showed the original scalar integer motion copy and the ordinary run-level reader. The [DSP assignments](dispatch.csv) include 735 samples in the MMX IDCT add routine, 89 in the MMX put routine and 94 in SSE block clearing. Multiple slots can point at the same function, so count each sampled function once. The separate motion experiment addresses the copy.

## Correctness boundary

In FFmpeg's one-time MPEG-4 decoder initialization, derive each table from its existing FFmpeg inter table for that quantizer. The table stores a signed 16-bit level, original run including the end-of-block marker, and total consumed bits. Secondary codes and escapes without a complete cached token leave the bit counter untouched and take the original reader. A hit still reaches the original scan index and last-coefficient checks. No extra source padding, skipped coefficients, changed inverse transform or discarded frames are required. The inherited FFmpeg bitstream reader configuration remains unchanged.

The lab variants use the following approaches.

| Variant | Experiment |
| --- | --- |
| vlc | 10-bit C, 32 quantizer tables and empty inter-block bypass |
| long | Additional direct entries for longer codes in the low prefix range |
| hot | Handwritten i686 packed token loop |
| twin | Two 10-bit lookups from the same source word when possible |
| wide | Secondary 13-bit lookup after a miss in the hot assembly loop |
| hotall | The hot loop also handles ordinary intra AC coefficients |
| clean10 and clean11 | C with a non-null prefix pointer and an intra AC table |
| dual | Fuse complete pairs of short nonterminal symbols |
| packed13 | Packed register load and compressed 13-bit lookup |
| tight10, fixed10, double10 and fixeddouble10 | Alternative compiler layouts, optional shared source windows |

Only the variants in the physical CSVs have physical timing evidence. All other variants are isolated experiments. None changes default decoder dispatch merely by being present here.

## Original Xbox comparison

The regular-kernel data below comes from a 91% seek on the same B3 MPEG-4 Simple Profile file. The peak window contains 570 source timestamps from 586.000 through 604.967 seconds. FPS counts distinct presentation receipts over elapsed refresh intervals at nominal 60 Hz. Mixer deficits cover the entire diagnostic trial, including its tail. The measurements include application observers and exclude OXOS.

| Variant | Peak fps | Missing mixer audio in trial |
| --- | ---: | ---: |
| Disk reader and constrained AVIO control | 27.824 | 1,493 ms |
| vlc | 29.105 | 597 ms |
| long | 28.617 | 896 ms |
| hot | 28.859 | 747 ms |
| twin | 29.155 | 533 ms |
| wide | 29.155 | 555 ms |
| vlc and both motion changes | 29.507 | 320 ms |
| vlc, motion and aligned disk reads | 29.974 | 0 ms |

Each matched window has all 570 timestamps. The 0.05 fps difference between the C and fastest assembly variants is too small to prefer assembly on this evidence. The combined run spent 99.27% CPU in this window. Sustained speed, frame cadence, seeking and clean-release acceptance need independent checks. See [peak](vlc-peak.csv) and [tail](vlc-tail.csv) for individual XBE, executable, component and screen trace SHA-256 identities, cadence, memory and queue diagnostics.

## Build one Xbox object

Use Python 3.10 or newer, LLVM 21.1.8 and the matching extracted XODK. Set LLVM_BIN to the Windows LLVM bin directory and XODK_SDK to the SDK root. Set $ff to the configured n9.1 tree built by the Omega player recipe and $out to a fresh disposable folder outside the source. Run the examples in PowerShell from this directory.

    python -B build.py $ff $out --variant vlc

Link $out/vlc.o before libavcodec.a. Do not force the entire archive into the link. The object replaces mpeg4videodec.o, has the same 35 global definitions and needs no helper objects. Remove the override for the baseline. [variants.json](variants.json) pins generated source and object SHA-256 for each recipe. The preferred object is 4d17526fa95980625f68d9b4bfc847ab27216ea7417f8d6410675980230a2125. Builds check both defined and undefined symbol sets against the configured reference. The opt-in --allow-new-compiler switch prints a differing object digest for rebaselining while preserving the source and symbol checks.

    (Get-Content ./variants.json -Raw | ConvertFrom-Json).PSObject.Properties.Name | ForEach-Object {
        python -B build.py $ff $out --variant $_
        if ($LASTEXITCODE) { throw "Failed to reproduce $_" }
    }

## Replay on the host

The tested environment was MSYS2 MinGW-w64 GCC 16.2 on Windows. The movie files are separate inputs. Use a clean native FFmpeg n9.1 tree for $hostFF. The measurements reused a small existing MOV/H.264 build and compiled only the missing MPEG-4 objects into the test folder. To reproduce the initial host tree, run these commands in MinGW Bash from a clean FFmpeg source root.

    ./configure --cc=gcc --arch=x86_64 --target-os=mingw32 --disable-everything --disable-autodetect --disable-programs --disable-doc --disable-network --disable-swscale --disable-swresample --disable-avdevice --disable-avfilter --disable-x86asm --enable-decoder=h264 --enable-parser=h264 --enable-demuxer=mov --enable-protocol=file --disable-debug --disable-w32threads --disable-pthreads
    make -j2

Return to this directory in PowerShell with GCC on PATH. $test must be an empty native test folder separate from the target. Use a fresh folder when changing toolchains, FFmpeg trees or compile flags. $movie is the B3 input and $movies contains the nine Q3, Q4 and Q5 Big Buck Bunny, Sintel and Tears of Steel encodes.

    python -B verify.py $hostFF $test $movie --variant vlc --start-ms 598000
    python -B meter.py $hostFF $test $movie
    python -B fixtures.py $test --ffmpeg $encoder --variant vlc
    $movies=(Get-ChildItem $filmDir -Filter '*.mp4').FullName
    python -B verify.py $hostFF $test $movies --variant vlc --reuse --full
    python -B full.py $test --variant vlc --film-dir $filmDir
    python -B workload.py $hostFF $test $movies
    python -B scenes.py $test

The preferred C variant matched all **173,895 frames across nine complete movies**. [Whole-stream results](full.csv) contain the YUV SHA-256 and a separate digest of the per-frame timing, picture type and Adler-32 table. The native control executable SHA-256 was f982f0884374b34233f52318e700089d8c50f9e08ffa3a85f828e2c075f37135. The candidate executable SHA-256 was 9f054444b354f36c2064becde24feb22b5ddb52c6cb13bff0e9f3272b44acbbd. Those exact host executables predate the added test-only codebook checks and used the same pinned candidate source.

The host reference and candidate use the same generic IDCT. Comparing their pixels isolates entropy decoding. It cannot establish the exact pixels of the Xbox MMX IDCT or the physical renderer. Each native test checks the cached entries against original variable-length codewords for every quantizer and all 8,192 lookaheads. A zero entry must fall back if no short code is complete. Frame checks cover presentation timestamps, picture types, per-frame Adler-32 and a whole-stream SHA-256 over the visible Y, U and V bytes without row padding. No audio is decoded by this test.

For hot, twin, wide and hotall, verification first runs the original i686 loop in a native 32-bit test with 2,621,440 comparisons against a bit-by-bit reader. The 64-bit host decoder uses the same integer operations with address operands widened to 64-bit pointers. The assembly cases require LLVM_BIN as well. All 14 variants matched the reference B3 598–600 s output. The included [generated cases](fixtures.csv) cover 540 frames for each of the 14 variants with FFmpeg 9.0.2 encoding. Select each desired variant using verify.py before passing its name to fixtures.py. Fixtures are regenerated only inside the disposable test folder.

To repeat the instruction sample extraction use the matching unstripped executable and OXOS capture. The diagnostic executable SHA-256 was ffcd5e48fe1c90ae0a07fa6fddb5f8d799c7343c6c7070402d86319ab26bf7ab. The capture SHA-256 was 66db09414cd775fc18b817d555aa2a6d8659834acad61d91468ed018315aa42c.

    python -B eips.py $profile $exe
    python -B dispatch.py $profile $exe

## Source workload

The [input identities](inputs.csv) cover three encodes of each film. The [Blender Studio films](https://studio.blender.org/films/) are Big Buck Bunny, Sintel and Tears of Steel. All are stored locally as MPEG-4 Simple Profile for this test. The Big Buck Bunny donor has a burned-in 1920×1080 label. Its encoded test resolution is 1280×720. The other files preserve wider movie aspect ratios with 1280×546 or 1280×572 active rasters. Tears of Steel also has a donor overlay and was re-encoded as MPEG-4 Part 2.

The [fixed-scene counts](scenes.csv) compare Q3, Q4 and Q5 in the same source intervals. In the Big Buck Bunny credits at 586–605 seconds the texture coefficient rate falls from 4.61 to 3.75 to 2.97 million symbols per second. Residual blocks stay between 265 and 277 thousand per second, so coarser quantization cannot be assumed to reduce the entire CPU workload in the same proportion.

The host workload reader records the number of run-level symbols and residual blocks per decoded picture. An intra block always contributes to the block count. An inter block contributes when coded. Only the non-reordered I and P footage in this corpus is accepted. A 16×16 prediction is classified by half-pixel components of its motion vector. Integer motion includes zero motion and skipped predictions. Frame count and macroblock totals are checked. The [workload table](workload.csv) shows the maximum source rates over moving windows with exclusive end times. These are workload indicators. They do not establish Xbox frame rate.

For example, the 19-second Big Buck Bunny Q3 texture peaks are scrolling credits. The 543.033–562.033 interval produces about 4.67 million symbols per second. The original 586–605 trial contains the 5-second peak around 597–602. For varied footage, use 424–438 seconds for flying leaves and the squirrel or 79–84 for the bunny and butterfly. Sintel Q3 reaches about 5.04 million symbols per second during the 828.667–847.667 credits. Its 198–203 second dragon scene provides a visibly different workload. Tears of Steel Q3 reaches its maximum 5-second residual rate at 468.292–473.292 during fast-moving robot action. Its coefficient peak at 592.5–611.5 is animated credit artwork.

## Attribution and licensing

The transform and original optimization code here target FFmpeg n9.1. Its [MPEG-4 reader](https://github.com/FFmpeg/FFmpeg/blob/master/libavcodec/mpeg4videodec.c) is copyright Fabrice Bellard, Michael Niedermayer and FFmpeg contributors. The generated code retains the original copyright and LGPL-2.1-or-later notices. It uses FFmpeg's [run-level tables](https://github.com/FFmpeg/FFmpeg/blob/master/libavcodec/rl.c) and H.263 codebook. [FFmpeg's general multi-symbol VLC facility](https://www.ffmpeg.org/doxygen/6.1/vlc_8h.html) provides historical context. These Xbox-specific lookup loops were written for this experiment. Preserve FFmpeg's license and corresponding source when redistributing modified builds. The OXOS report helper follows the Omega GPL-2.0-or-later license. No movie files, proprietary binaries or hardware configuration are included.
