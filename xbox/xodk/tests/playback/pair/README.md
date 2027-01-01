# Direct input for implicit weighted H.264 prediction

This optional decoder experiment eliminates one predictor copy from eligible B-picture blocks. Host pixel checks pass. The supplied timing records measure prior Xbox builds, so a speedup still needs an isolated physical A/B.

## What the traces show

[Packet analysis](phases.csv) matches all 1,100 packet timestamps and sizes per source against the earlier isolated decoder in the assembly experiment. Output PTS identifies frame types because presentation can lag input. The elapsed packet clocks include preemption. Different application and standalone surface layouts prevent treating their difference as a pure rendering cost.

* In the 24 fps source, packets 600 through 950 took 17.889 seconds in the decoder alone for a 14.625-second budget. Two I packets contributed 113 ms of the deficit, 128 P packets 1,979 ms, and 221 B packets 1,171 ms. B packets averaged just 865 bytes but needed 46.97 ms each. The 100 packets beginning at 720 took 5.625 seconds in that decoder. Fixing I-picture stalls alone cannot close this gap.
* [Before I packet 285](gaps.csv) the preceding decode returned 228–325 ms before the next decode began, in four whole-player runs. The 158,971-byte I packet then took 168–198 ms. The RAM probe saw no intermediate gap and took 110 ms in the decoder. I packet 721 carried more compressed bytes and had a 1–11 ms gap in two runs. The waiting interval includes fetching, audio handling, thread scheduling and any deliberate pacing. In YouTubeStream.cpp, Lane::Ready can enter Load and wait on the entire next range group before Playback::Read even chooses a packet. Timing the future wait, Run construction, worker launch and packet allocation separately would distinguish these. These timings do not establish a NIC failure.
* In the 25 fps source, packets 648 through 1099 used 19.971 seconds of isolated decoder time for 18.08 seconds of source. B pictures accounted for more than half the deficit. [Earlier OXOS profiles](oxos.csv) cover a different interval on this same 25 fps title. Its 91 B positions from 500 to 1,399 bytes, each measured in four profiles, averaged 39.56 ms of scheduled packet time. Quarter-pixel interpolation, chroma motion and weighting accounted for 25.1%, 13.8% and 7.1% of samples. These proportions do not apply automatically to the 24 fps title.

## Mechanism and limits

FFmpeg's mc_part_weighted ordinarily reconstructs one predictor in the destination and a second in temporary storage. It then blends the two. For progressive 8-bit 4:2:0 implicit biprediction, a vector landing on whole luma **and chroma** samples can supply those bytes directly. The candidate computes the other predictor in the destination, then passes the checked reference to the existing blend. If the raw source is list zero, it exchanges the weights. For implicit weights `w0 + w1 = 64`, exchanging the two pixel inputs and both weights preserves the rounded weighted sum. The reference remains read-only. No frame, coefficient, loop filter or rounding operation is discarded.

The code checks both reference indices, complete frame references including the delayed-display bit, a conservative 16×16 in-frame region, and all three strides. Fractional predictors, explicit weights, fields and unsupported formats use the existing implementation. It leaves FFmpeg's reference management and edge handling intact. The raw source can be unaligned. This trial targets the scalar C and Omega MMX weight functions which support those accesses.

## Reproduce

In a disposable directory follow the Pentium III trial through cache.py and weight.py, using the existing n9.1 tree, SDK, NASM and LLVM environment variables. Keep configure.py and the generated prefetch directory together. Set `FFMPEG_HOST` to the separate static host tree built for the layout kit. Run from this kit in PowerShell.

~~~powershell
$work = (Resolve-Path ../scratch).Path
$layout = (Resolve-Path ../layout).Path
$env:FFMPEG_HOST = (Resolve-Path ../FFmpeg-n9.1).Path
python -B pair.py "$work/prefetch" ./out
python -B check.py ./out $layout "$layout/out/control" 480 ./bunny24.mp4 ./h2420.mp4 ./b2420.mp4 --fast
python -B check.py ./out $layout "$layout/out/control" 480 ./bunny24.mp4 ./h2420.mp4 --reuse
python -B check.py ./out $layout "$layout/out/tightcolor" 480 ./bunny24.mp4 ./h2420.mp4 --weight $work
python -B check.py ./out $layout "$layout/out/tightcolor" 240 ./bunny24.mp4 ./h2420.mp4 --mode 2 --reuse --fast
python -B phase.py ../raw-traces ../p3 ./audit
~~~

The host checks need the layout kit's generated control and tightcolor directories. `--reuse` reuses the just-built layout and weighting choice. `--mode 2` limits the allocator to one simulated contiguous slot, forcing the remaining allocations through CPU fallback. The phase command reads historical deep.py traces plus the original p3 CSVs and does not require the SDK. To test on the console, **replace** cache.o with out/pair.o while retaining the other experimental decoder objects unmodified. The only public routine is ff_h264_hl_decode_mb. Use the exact same compressed prefix for timed runs, including the hard 553–1016 interval, and run separate verification passes. Compare repeated A/B/B/A measurements before adoption.

The local BBB24 stress fixture was derived offline from a local Blender Foundation Big Buck Bunny 1920×1080 30 fps copy with file SHA-256 `daf180c6663c82b33d168ca1f3386a1f6cda9808d526ec441d7a6e48bb117086`. It is a different representation from the native stream. With FFmpeg 9.0.2 Gyan essentials, the generated file's SHA-256 was `0ee60cecf80771701597d05f457319df3a07a2d1d822207ed3dc7228316473ea`.

~~~sh
ffmpeg -hide_banner -loglevel error -nostdin -threads 1 -filter_threads 1 \
  -ss 00:00:23.000 -i Bunny.mp4 -an -map 0:v:0 -vf 'scale=1280:720:flags=bilinear,fps=24' \
  -frames:v 480 -pix_fmt yuv420p -c:v libx264 -preset veryfast -threads 1 -crf 22 \
  -profile:v high -x264-params 'bframes=3:b-pyramid=none:weightb=1:ref=3' -n bunny24.mp4
~~~

All visible Y, U and V byte hashes matched the separately linked unmodified n9.1 host decoder in [Fast](fast.csv) and [normal](ref.csv) modes. Fast disables deblocking and enables FFmpeg's fast flag on both sides. It is a quality tradeoff. Additional runs used [the generated MMX blend and rotating 1344/640 placement](mmx.csv) and [forced spills with Fast mode](mmx-spill.csv). The host runs compile the weighting source for x86-64. They cannot certify target speed, ABI or compiler behavior. A second object generation reproduced the Xbox disassembly and relocation targets.

On the 480-frame local BBB24 fixture, this path covered 111,946,688 of 189,712,768 implicitly weighted luma pixels. That is about 25.3% of all output luma positions. Including both chroma planes it avoids approximately 168 MB of intermediates written and read back, which is a logical copy count. Cache effects determine actual memory traffic. The numbered local High clip covered only about 2.0% of output luma positions and the Baseline clip never entered this path.

## Attribution

The optional change is derived from Michael Niedermayer and other FFmpeg authors' [n9.1 H.264 macroblock decoder](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mb.c) and [prediction template](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mc_template.c). Keep the original headers and LGPL-2.1-or-later notices. It also uses the Omega Pentium III prefetch and weighting experiments. Host orchestration and reports follow their file-level SPDX notices. The [Big Buck Bunny film](https://peach.blender.org/) is © Blender Foundation under CC BY 3.0. Fixture changes are an excerpt, scaling, cadence conversion, silent encode and recompression. No footage, media URL tokens or SDK binaries are included.
