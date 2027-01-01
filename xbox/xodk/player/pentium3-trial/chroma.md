## Optional Pentium III H.264 chroma interpolation

Run the ordinary scratch trial, `cache.py`, `weight.py` and `motion.py` first. Keep `chroma.py`, `chroma.cmake` and `validate_chroma.c` in that same directory. With the existing PowerShell variables from the main instructions, build the seven-register neighbor-cache variant and test the replacement object.

```powershell
python -B "$recipe/entropy/build.py" --out "$work/entropy-out"
if ($LASTEXITCODE) { throw 'Entropy trial failed' }
python -B "$work/chroma.py"
if ($LASTEXITCODE) { throw 'Chroma tests failed' }
$include = (Join-Path $work 'chroma.cmake').Replace('\','/')
```

Use this include in the isolated CMake invocation. For a matched control change only `eighth.o` to `fast.o` in a copy of the include in the same directory. Use identical source, render path, reference-plane layout, kernel, flags and frame window. The scratch decoder objects do not enable the separate surface changes.

The experiment specializes 8-bit, eight-pixel-wide H.264 chroma prediction. Full 8x8 copies use SSE1 MOVLPS. Half-pixel cases use MMXEXT PAVGB. At other one-dimensional fractions, complemented PAVGB computes rounded-down intermediate averages. Only the final average rounds up. For example, a 7-to-1 blend rounds down twice before averaging with the dominant sample. Two-dimensional interpolation carries the preceding unrounded horizontal row forward. The table holds integer weights and their complements. Normalization and rounding occur once at the end of the two-dimensional operation. Widths 2 and 4 and higher bit depths keep their existing dispatch.

The host harness checks 24,576 luma blocks, 98,304 chroma blocks, 8,192 wide-stride chroma blocks and 65,536 extra blocks covering every ordered byte pair at each one-dimensional phase on each axis for put and average. Tests include 640/672-byte chroma pitches, negative strides, pixel extremes, guards and x87 state checks. The 25,769-byte i686 `.text` section reproduced SHA-256 `31f61c005dbbdb20510cd7a62a0c68ed5a8e9c9970accac9d6a044bd25a71b0e`. These are kernel comparisons with FFmpeg n9.1 scalar C. Real playback on the original Xbox requires a separate test.

### Sources

The generated file adapts the existing LGPL-2.1-or-later trial and retains its FFmpeg n4.4 notices. Preserve the original license notices and corresponding source when distributing derivatives. The original [FFmpeg chroma assembly](https://github.com/FFmpeg/FFmpeg/blob/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1/libavcodec/x86/h264_chromamc.asm) by Zoltan Hidvegi and Loren Merritt remains linked for other paths. The replacement arithmetic and loops are new. The [2007 FFmpeg discussion](https://ffmpeg.org/pipermail/ffmpeg-devel/2007-February/025476.html) identified guard problems in smaller writes and considered tabulated weights. Its MPlayer timings used a low-resolution MPEG-4 workload. [OpenH264's motion compensation](https://sources.debian.org/src/openh264/2.3.1%2Bdfsg-3%2Bdeb12u2/codec/common/src/mc.cpp) independently separates copies from fractional cases and uses SSSE3 on its eight-wide x86 path. Neither project's reported performance was used as an Xbox measurement.
