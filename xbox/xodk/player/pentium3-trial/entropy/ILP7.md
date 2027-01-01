## Optional i386 CABAC scheduling variant

Copy ilp7.py beside the portable build.py. Complete build.py first with
the same SDK, LLVM, FFmpeg reference and isolated output directory, then
run the following from the recipe directory.

~~~powershell
python -B ilp7.py --out .\out
~~~

Select out/ilp7.cmake in place of out/fastcache.cmake. This preserves the
non-CABAC objects selected by the original build. To combine with CAVLC,
pass out/ilp7.cmake as the base include when running cavlc.py.

The change moves the comparison threshold off the serial range dependency
by computing floor(low / 2^17) + 1 in ECX during the probability lookup.
It shifts the subrange after choosing the next range. The bitstream
refill uses BSF on the nonzero low register, whose sentinel bit is at
position 16 or higher when refilling. The emitted code needs no BMI1,
LZCNT or additional integer register.

This is an i386 adaptation of the ideas in FFmpeg contributor Ramiro
Polla's [MPS/LPS scheduling](https://github.com/FFmpeg/FFmpeg/commit/c8020cfc0da385e14ebddd398aa39f3c908bbcd7)
and [refill change](https://github.com/FFmpeg/FFmpeg/commit/658b21547452f3c3d2c0b5fceb9037f3e7db4dbd).
The generated header retains Michael Niedermayer's original notice and
FFmpeg's LGPL-2.1-or-later terms. Keep the corresponding sources and
license with generated derivatives.

The replay passed the full private-helper comparison in the CABAC recipe,
with 40,834 bytes of text and .text SHA-256
4af74ed2e20fccd5b0c12f79069f3bfd4619d465b06df4ed2f414e01d82b51e0.
Host speed probes varied, so retain only on matched console evidence.
