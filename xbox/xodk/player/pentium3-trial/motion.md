## Optional Pentium III H.264 motion prediction

Run the steps for the ordinary trial, prefetch and CABAC first. Keep `motion.py`, `validate_qpel.c` and `motion.cmake` beside `configure.py` in the same isolated scratch directory. Then use this PowerShell step and the CMake invocation in the main instructions.

```powershell
python "$work/motion.py"
if ($LASTEXITCODE) { throw 'Motion prediction checks failed' }
$include = (Join-Path $work 'motion.cmake').Replace('\','/')
```

Select `-DOMEGA_PIII_MOTION=fp`, `slide` or `fast` in that CMake command. The include defaults to `fast` with the original weighting code. For a weighted test, run `python "$work/weight.py"` after the standard trial and add `-DOMEGA_PIII_WEIGHT=ON`. That switch requires the [separate weighted prediction trial](weight.md). Compare to `cabc.cmake` for original weights or `weight.cmake` for experimental weights. Each choice replaces only `legacy.o` in the corresponding link.

- `fp` replaces the 8-bit 16x16 integer-position put operation. It copies four groups of four rows using SSE1. MOVAPS requires the source, destination and stride to be 16-byte aligned. Other cases use MOVUPS. The copy never enters MMX state. Full-pixel averaging keeps the prior implementation.
- `slide` handles 8-bit horizontal quarter, half and three-quarter luma samples at widths 8 and 16, for put and average. The old 16x16 wrapper invokes four 8x8 routines. A single row loop now processes four output samples at a time and keeps two overlapping taps for the next four. The exact six-tap numerator is `a - 5b + 20c + 20d - 5e + f + 16`. Arithmetic right shift by five and byte clamping precede any rounded averages. EMMS releases the MMX state once per block.
- `fast` combines these two changes. Other prediction phases, chroma and high-bit-depth fallbacks remain unchanged.

Each variant links the actual i686 object into a freestanding host test. The checks cover 24,576 luma blocks, 98,304 chroma blocks and 2,048 extended cases with 1280/1344 strides in both directions, address offsets, random and extreme samples, guards and x87 cleanup. Comparisons use the n9.1 scalar reference. The following machine-code identities matched in the isolated replay. Full object hashes can change with COFF timestamps and debug paths.

| Object | .text bytes | .text SHA-256 |
| --- | ---: | --- |
| `fp.o` | 19,817 | `1f11403b10c376ebd9afedd254e67bfdbe038deb52908af2bba2fdeeb3d38d60` |
| `slide.o` | 21,753 | `84f3d136a9e525e0c10bf4a1ca93bfc21848d4c7ea27d3f17840786d45ab2ff2` |
| `fast.o` | 22,041 | `7daa4648dd4a2540c9560d64bccd5f1fdec4d8e6bf53d267ac761858c6a0cea9` |

These checks cover individual dispatch operations. Test representative streams on hardware for frame conformance and playback cost. A host timing ratio cannot predict original Xbox throughput, especially for unaligned SSE loads.

The generated files derive from the trial's FFmpeg n4.4 [H.264 wrappers](https://github.com/FFmpeg/FFmpeg/blob/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1/libavcodec/x86/h264_qpel.c), [interpolation routines](https://github.com/FFmpeg/FFmpeg/blob/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1/libavcodec/x86/h264_qpel_8bit.asm) and [full-pixel routines](https://github.com/FFmpeg/FFmpeg/blob/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1/libavcodec/x86/fpel.asm). Preserve the FFmpeg LGPL-2.1-or-later notices including those of Michael Niedermayer, Loren Merritt, Daniel Kang and the other named authors, and provide the corresponding source and license when distributing derivatives. The generated sliding-window and SSE1 copy kernels are part of this experimental adaptation.
