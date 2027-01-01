# Xbox Release playback objects

The XODK application can link these 14 i386 objects before its existing FFmpeg archives. The build runs locally. The input trees and installed libraries stay untouched. Python runs on the build host only.

## Inputs

Use the [XODK application setup](../../../README.md#xodk-application) and keep the configured FFmpeg tree after installation. Paths below refer to the Omega checkout root. In MSYS2, use paths the selected Python can read, for example `C:/work/ffmpeg` with Windows Python.

| Input | Tested version or contents |
| --- | --- |
| Host | Python 3.11+, LLVM 21.1.8 including Clang, Clang++, llvm-ar and llvm-nm, NASM 3.02. Set `LLVM_BIN` and `NASM_EXE` if needed. |
| `XODK_SDK` | Extracted Windows v0.1.16-BETA SDK with its original libxodk.a |
| `XODK_SOURCE` | [Matching source](https://github.com/kooscode/xodk/tree/95f3df3fa0dda94e9c685883062b5909cacb977c) |
| `CGLM_ROOT` | [Matching cglm](https://github.com/recp/cglm/tree/144d1e7c29b3b0c6dede7917a0476cc95248559c), defaults to `$XODK_SOURCE/third_party/cglm` |
| `FFMPEG_REF` | [FFmpeg n9.1](https://github.com/FFmpeg/FFmpeg/tree/n9.1) compiled in place with [build-ffmpeg.sh](../build-ffmpeg.sh), including its target objects |
| `FFMPEG_PREFIX` | Installation from that same build |
| `FFMPEG_44` | Source root of [FFmpeg n4.4](https://github.com/FFmpeg/FFmpeg/tree/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1). Only the nine files listed in [n4.4.sha256](n4.4.sha256) are read. No old FFmpeg build is required. |

For a standalone preflight or to reproduce the generated objects separately, run the following. Omit `--check-only` to compile. The application build normally handles this invocation and the final link.

```sh
python3 -B xbox/xodk/player/codecs/build.py \
  --prefix "$FFMPEG_PREFIX" --out xbox/build/playback-objects \
  --ffmpeg "$FFMPEG_REF" --legacy "$FFMPEG_44" --check-only
```

The two source arguments default to their environment variables. A different SDK, unsupported input or changed executable section fails the optimized build. Configure with `-DKODI_XODK_OPTIMIZED_PLAYBACK=OFF` to use the standard player path with the normal Xbox FFmpeg prefix. Avoid reusing a CMake build directory across toolchains.

## What gets linked

| Objects | Purpose |
| --- | --- |
| fastcache, cache | n9.1 H.264 CABAC with an aligned entry, seven-register internal code, packed motion-vector rows, guarded non-MBAFF cache fill and a reference prefetch pattern for 8-bit 4:2:0 |
| fusion, fpel, h264_qpel_8bit, h264_chromamc | MMX/MMXEXT and SSE1 motion compensation, including fused fractional phases and width-specific copy paths |
| h264dsp, dsp, h264_idct, h264_deblock | Bounds-checked weighting plus legacy inverse transforms and deblocking for 8-bit 4:2:0. Other depths retain FFmpeg defaults. |
| denseescape, hpeldsp_init | MPEG-4 Part 2 inter coefficients with a signed VLC table, bounded escape fast path and original parser on a miss, plus aligned and unaligned motion copies and vertical half-pixels |
| bind | XODK GL adapter for borrowed, fence-protected luma and chroma planes |
| seek | Preserve the 64 KiB custom read buffer when FFmpeg would grow it based on the index. Keep upstream seek thresholds and other I/O modes. |

The helper accepts both n9.1 weighting inputs, before or after Omega's H.264 template patch. The motion input needs Omega's existing Pentium III motion patch. Input and output hashes bracket each diff. The newer parser, demuxer, error handling and generic dispatch remain in n9.1. The legacy assembler defines additional CPU paths. Only Pentium III-compatible functions are installed in the replacement tables. MMX entries restore x87 state at their ABI boundary.

The CMake include `objects.cmake` exports `OMEGA_CODEC_PREFIX`, `OMEGA_CODEC_BINDER` and the ordered `OMEGA_CODEC_OBJECTS`. Supply these as direct objects to the application target, with the normal static libraries later in the link. Do not use whole-archive on FFmpeg. Network checksum support is separate from this object set.

The adapter exposes the following functions to the player.

```cpp
extern "C" uint32_t XboxVideoFence();
extern "C" bool XboxBindVideoPlanes(const GLuint*, const uint8_t* const*, const int*, int, int);
```

A successful bind borrows decoder memory. Keep references until the corresponding GPU use completes. A failed bind needs the player's upload fallback. Verify the SDK again before changing private texture layout, fence handling or cache management.

## Verification and maintenance

The helper verifies source hashes, private graphics headers, SDK library identity, target configuration and individual archive members. It checks exported functions and all 14 COFF executable sections against the ordinary stack evaluated at Omega revision `ffd0db7ff7`. The [pins](pins.json) record machine code separately from whole-object identities. NASM uses reproducible output and Clang maps source paths in line tables. Each keyed output directory contains generated source and `objects.json` with whole-file hashes. Repeated invocations verify the cached objects before returning them.

The [ordinary control](../../tests/playback/lan/combined/ordinary.md), [H.264 validation](../pentium3-trial/README.md), [motion checks](../../tests/playback/motion/README.md) and [coefficient tests](../../tests/playback/dense/README.md) document the original measurements and alternatives. Those trees are independent of this build. The measured control included additional application and network changes. Matching these object sections alone cannot establish identical XBE behavior or playback acceptance. Recheck host parity, generated code, actual launch, seeking, clean stop and repeat playback on the regular kernel before accepting new pins.

## Attribution

The FFmpeg edits and generated decoder adaptations are LGPL-2.1-or-later. Preserve the source notices in generated files and the corresponding [FFmpeg license](https://github.com/FFmpeg/FFmpeg/blob/dc91b913b6260e85e1304c74ff7bb3c22a8c9fb1/COPYING.LGPLv2.1). The n4.4 paths include work by Michael Niedermayer, Loren Merritt, Daniel Kang, Zoltan Hidvegi, the x264 project and other FFmpeg contributors. The x264 x86inc macro file carries its own permissive notice. The MIT adapter derives from XODK's OpenGL texture implementation and Omega's GPU binder. Keep the [XODK notice](LICENSE-XODK.txt) with that code. The application packages the [LGPL text](COPYING.LGPLv2.1) from n9.1 and the [x86inc notice](LICENSE-x86inc.txt) from the generated macro file alongside the SDK notices. Treat the generated XISO directory as a local test package. Retain the two source revisions, corresponding sources, patches, build scripts and relinking materials with a static release.
