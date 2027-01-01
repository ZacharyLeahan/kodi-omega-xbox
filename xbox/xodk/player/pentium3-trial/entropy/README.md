# Optional XODK H.264 CABAC trials

This recipe builds two 32-bit Pentium III objects from the configured FFmpeg
n9.1 tree. It leaves that tree untouched. Keep the generated includes and
objects in a private build directory.

## Rebuild and verify

Use Windows x64 with Python 3.10+, LLVM 21 for Windows including Clang,
llvm-nm and lld-link, and the XODK 0.1.16-BETA SDK. The host must be able
to run x86 console programs. Run from this directory in PowerShell. Change
the three input paths to your local paths. No NASM is needed for this part.

~~~powershell
$env:FFMPEG_REF = 'C:\src\ffmpeg-n9.1-xodk'
$env:XODK_SDK = 'C:\sdk\xodk'
$env:LLVM_BIN = 'C:\sdk\llvm\bin'
python -B build.py --out .\out
~~~

FFMPEG_REF must contain the Xbox configuration, config.h, and the original
CABAC and motion prediction sources. The script verifies the selected n9.1
source files against sources.sha256 after normalizing line endings. The SDK
directory must contain include/ and include/stdlib/. Keep the checked FFmpeg
and SDK versions aligned with the destination application.

For the full A/B with the previous MMX and prefetch experiments, first build
those objects in their separate working directory, then use

~~~powershell
python -B build.py --out .\out --base-cmake ..\legacy-kernels\cache.cmake
~~~

Supply the path to the existing cache.cmake containing the other objects.
Use a base without a CABAC override. Set CMAKE_PROJECT_INCLUDE to the absolute
path of the generated safe7.cmake or fastcache.cmake when configuring the
isolated application. Select only one CABAC object. Compare with an identical
build that differs only in its CABAC selection. Clearing the include and
relinking removes the overrides.

| Object | Code bytes | SHA-256 of the COFF .text section on the tested LLVM build |
| --- | ---: | --- |
| safe7.o | 40,114 | c7fd38e7ed64bfc1b5853f60c55a2c323cdf918ca67396ab25833674e83f81a1 |
| fastcache.o | 40,898 | f6b956bb723b12b58fb10491f5061530bee963ccecc017f2d75cf7aa13412b4e |

The replay matched both code sections. COFF timestamps, path-bearing debug
sections and link relocations are separate from that comparison. Preserve
a hash of each actual XBE for console tests.

## Why this can help

The previous object defined HAVE_INLINE_ASM but the configured
HAVE_X86_7REGS was zero. FFmpeg still selected scalar context decoding and
the scalar coefficient significance loops. Forcing seven registers while
keeping -mstackrealign throughout fails because Clang reserves EBP. The
safe7 object retains force_align_arg_pointer on both externally callable
entry points and frees EBP in private functions. It enables FFmpeg's existing
i386 branchless context update and both significance scanners, while retaining
the upstream noinline rule for get_cabac_inline_x86. These compiler attributes
apply only to this translation unit. The old object measured 50,482 code bytes.

The fastcache variant adds a specialization for inter macroblocks in 4:2:0
frames without MBAFF. It folds constant neighbor indices and avoids duplicate
direct-cache setup for two reference lists. Intra, MBAFF and other chroma
formats retain the general logic. The specialized cache routine occupies
2,032 bytes, compared with 5,088 for the general routine in the safe7 build.
Motion rows use SSE1 MOVAPS and SHUFPS as bit copies. The motion table and
slice allocations must honor FFmpeg's 16-byte alignment contracts. Check
that contract before using a different allocator. No deblocking, reference
selection, bitstream bounds or frame-skip policy is changed.

## Scope of verification

Each object is checked for matching external symbols. Two host translation
units exercise the extracted private FFmpeg helpers with and without the
candidate changes. They run with the 32-bit Xbox compiler flags and a minimal
Windows entry point. The driver requires the explicit success value 19.

| Per variant | Comparisons |
| --- | ---: |
| Context and bypass bins, including signed bypass | 2,097,152 |
| Residual blocks, 4x4 and 8x8, luma and chroma, field and frame | 65,536 |
| Neighbor, motion, nonzero, direct caches and motion writeback | 32,768 |
| Coded block patterns with dependent context updates | 65,536 |

These randomized checks compare values, updated state, stream positions and
the touched caches. They cover the helpers in isolation. They do not test
full macroblock parsing, every possible stream, video frame checksums,
physical Xbox alignment or sustained playback. Real performance needs
matched console tests.

## Attribution

The generated sources retain original notices. The CABAC and motion
prediction code is from [FFmpeg n9.1](https://github.com/FFmpeg/FFmpeg/tree/n9.1/libavcodec),
copyright Michael Niedermayer and FFmpeg contributors under LGPL-2.1-or-later.
Keep the notices, corresponding source and FFmpeg license with derivatives.
The recipe itself uses the same license.

* [Martin Storsjö's seven-register requirement](https://github.com/FFmpeg/FFmpeg/commit/f1dba9e4988e78738ad9065e4639b82b8355774a)
  explains why the i386 register count matters.
* [The i386 noinline fix](https://github.com/FFmpeg/FFmpeg/commit/182663a58a7a099e02e76da3b0f96d63e5c26a6d)
  discusses register pressure when inlining into large functions.
* [Jason Garrett-Glaser's Atom changes](https://github.com/FFmpeg/FFmpeg/commit/6c3257654801d525aa61e6fb46022a2a3b12c074)
  provide historical context for the branchless path.

## Independent CAVLC variant

The two CABAC objects affect streams using CABAC only. FFmpeg's h264_slice.c
selects ff_h264_decode_mb_cavlc for CAVLC, including H.264 Baseline. The
decoder compiles a separate copy of the prediction helpers with CABAC(h)
set to zero. The following command builds that object with the same SDK
and FFmpeg inputs, and layers it over an existing fastcache selection.

~~~powershell
python -B cavlc.py --out .\vlc --base-cmake .\out\fastcache.cmake
~~~

For a standalone CAVLC experiment omit --base-cmake. Use the generated
vlcsparse.cmake as the only CMAKE_PROJECT_INCLUDE. Do not specify an
existing CAVLC override in the base. The CAVLC object leaves the CABAC path and other
codecs unchanged.

The CAVLC variant shares the aligned SSE1 row operations and inter 4:2:0
cache specialization. It also uses FFmpeg's initialized coefficient and
total-zero tables to derive a 512-byte lookup. With predicted nonzero
count below four, an eight-bit prefix can describe an empty block or a
single trailing one, including its sign and placement. The shortcut only
runs on complete matches. All other prefixes continue through FFmpeg's
ordinary reader. Chroma DC bypasses this shortcut.

The host check uses the real n9.1 VLC initialization, including
[vlc.c](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/vlc.c)
and [libavutil/reverse.c](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavutil/reverse.c).
It checks 208,896 block cases covering all 256 initial prefixes, 17 neighbor
counts, eight bit alignments, AC with 15 and 16 coefficients, luma DC, and
two coefficient widths. It also compares 32,768 neighbor and writeback
cases. The synthetic suffixes do not exhaust the full bitstream space.
The allocation and logging stubs belong only to the host tests.

The replayed vlcsparse.o was 33,606 code bytes. Its .text SHA-256 was
850d24b5349ef879ea3f7b8edf071b14102623b3349fc08b583c89761add3621.
Keep the original copyright and LGPL-2.1-or-later notices from the
[FFmpeg CAVLC decoder](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_cavlc.c)
and the other FFmpeg sources with generated derivatives.
