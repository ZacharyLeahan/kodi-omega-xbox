## Optional Pentium III weighted prediction

Use the same PowerShell session after the host checks, prefetch and CABAC steps. Keep the four files `weight.py`, `weight.cmake`, `xbox_weight.h` and `validate_weight.c` together with `configure.py` in the scratch directory. Run the following before configuring the isolated application.

```powershell
python "$work/weight.py"
if ($LASTEXITCODE) { throw 'Weighting checks failed' }
$include = (Join-Path $work 'weight.cmake').Replace('\','/')
```

Compare with `cabc.cmake`. The include replaces only `h264dsp.o` with `weighted/h264dsp.o`. The script starts from the unmodified FFmpeg n9.1 reference tree and preserves Omega's earlier object for the control.

- For 8-bit blocks of width 8 or 16, the new MMXEXT loops load constants once per block, process 8 pixels per vector and issue EMMS on return. Identity weights bypass the loop. Widths 2 and 4 and depths 9, 10, 12 and 14 retain FFmpeg C.
- H.264 implicit biprediction has weights summing to 64. Computing `d + (((s-d)*ws + 32) >> 6)` needs only one multiply per pixel. The largest intermediate magnitude is 32,672. In the special 3-to-1 and 1-to-3 blends, an exact rounded-down average followed by a rounded-up average uses MMXEXT PAVGB and complements. Arbitrary explicit biprediction uses signed 32-bit PMADDWD sums so negative weights and +128 survive.
- The host harness links the same i686 object as the application and compares against n9.1 scalar C. It checks 98,304 blocks across five depths and four widths, guard bytes, numerical extremes, negative strides and x87 cleanup. It also enumerates all 65,536 ordered 8-bit pixel pairs for each of 193 implicit weight pairs, totaling 12,648,448 comparisons. Rebuilding with the tested toolchain reproduced all 79,994 bytes of `.text` with SHA-256 `dc2500788d6fa46638085db0d901e42db2ba8fc640ca3aa275a00285c3d070ae`.
- Only streams actually using weighted prediction should benefit. Equal implicit weights bypass these functions in FFmpeg's motion compensation code. Use a known weighted Main or High profile sample for timing. Compare decoded frame checksums before treating kernel checks as full decoder conformance.

The new loops implement Michael Niedermayer's [FFmpeg H.264 scalar equations](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264dsp_template.c). They are licensed LGPL-2.1-or-later. Preserve the original FFmpeg notices and provide corresponding sources and license with derivatives. Historical references include [the retired MMXEXT implementation](https://github.com/FFmpeg/FFmpeg/commit/5e09a6a68a3cb5b180736f14ce19dbb5308cd7c7), [ticket 4596 and the +128 correction](https://github.com/FFmpeg/FFmpeg/commit/e1009665759d4a3938dd2dd07b7e84d8bc9c5290) and [the later SSSE3 correction](https://github.com/FFmpeg/FFmpeg/commit/5e87080f2c73186066df0b9c43877b4af0beef3a). No historical weighting assembly is imported.
