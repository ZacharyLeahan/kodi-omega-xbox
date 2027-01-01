# Reproducing the Pentium III alternatives

Use an empty, disposable work directory outside the SDK. Follow the [FFmpeg kernel trial](../../../../../player/pentium3-trial/fusion.md) through generation and verification of fusion.o. Keep the prefetched source and entropy-out directories in the same work directory. Copy the files in this directory there alongside configure.py and fusion.cmake. Keep the environment variables from that trial, including the paths to the FFmpeg source, XODK, LLVM and NASM. Use the Windows host for executable checks.

Run from the scratch directory in PowerShell.

```powershell
python -B alternatives.py integer axis window mulhi selected stride1344 stride1408 packed triplet joint1408
if ($LASTEXITCODE) { throw 'alternative build failed' }
python -B strip.py
if ($LASTEXITCODE) { throw 'mixed phase verification failed' }
python -B reuse_build.py
if ($LASTEXITCODE) { throw 'cache verification failed' }
```

Each alternatives.py argument emits a separate CMake include. Use exactly one instead of fusion.cmake. A standalone three-plane run uses triplet.cmake. The 1408-byte fixed hint specialization plus copy uses joint1408.cmake. The regular [intermediate reuse](strip.md) include selects strip.o. For a rolling-register comparison change only strip.o to rolling.o in a scratch copy of strip.cmake. The checker tests both variants. Use an independent build tree and verify the object list, XBE identity, actual active pitch and resulting pixels. No changes are made to the SDK.

The [negative control](reuse.md) needs explicit frame lifetime hooks in a single-worker test fixture. In the combined timing probe, macroblock modes 0, 1, 2, 3, 4, 5 and 6 select baseline, three planes, fixed hints, both, whole-prediction reuse, counted reuse and request tracing. Multiply the mode by four. Add 1 for horizontal-first caching or 2 for the rolling version. The test selector in combo.c assumes matching renamed COFF symbols, a single decoder and one mode for each complete pass. It is a harness fragment and is excluded from the static releases.

For offline locality measurement, insert requests.inc immediately before the first luma qpel call in mc_dir_part with requests.h at file scope. Call p3_seq_reset before each decode session, p3_seq_ref on the luma base after each successful reference allocation, and p3_seq_save after draining. Use only complete, progressive 1280x720 8-bit YUV420 runs without frame threads, allocation fallback or lost records. The binary trace is little-endian, with four 32-bit header words (count, loss count, allocation count, version 1), then pairs of 32-bit words. The first packs the X and Y source coordinates, phase, 16-wide flag and avg flag. The second stores the current allocation and reference allocation generations in the high and low halves. The estimator works on the pre-blend sample domain. Build it with a C++17 compiler.

```sh
g++ -std=c++17 -O3 -Wall locality.cpp -o locality
./locality *.requests > locality.csv
```

The kernels and scalar-oracle adaptations carry LGPL-2.1-or-later notices. The H.264 interpolation work draws on [FFmpeg n4.4](https://github.com/FFmpeg/FFmpeg/blob/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1/libavcodec/x86/h264_qpel_8bit.asm) and the [current scalar template](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264qpel_template.c). Retain the corresponding FFmpeg sources and notices. The [prior project history](../../history.md) records the historical sources and ownership boundaries. The test driver and analysis portions have separate file-level licenses. No console credential, BIOS, executable, media file or downloaded video is included.
