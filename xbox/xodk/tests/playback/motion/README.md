# Two-row Pentium III motion and aligned file reads

These are independent experiments in a disposable FFmpeg n9.1 and player build. The motion routines extend [the existing Xbox dispatch](../../../player/pentium3-motion.patch). The FFmpeg files and motion code retain LGPL-2.1-or-later. Disk read-ahead and its harness are GPL-2.0-or-later.

## What the instructions changed

OXOS attributed 4.9 percent of CPU samples in the Q3 stress run to the pure 8- and 16-byte motion copies. Disassembly of put_pixels16_8_c shows two complete height loops with 32-bit moves. The first reloads the pitch at 0x10(%ebp) every row. Read two neighboring lines with unaligned SSE1 MOVUPS for a 16-byte predictor and MOVLPS/MOVHPS for two 8-byte predictors. Never read extra right-hand padding. The destination is likely to be the next IDCT input, so keep ordinary cached stores.

The vertical rounded and truncated paths shared consecutive rows but reloaded both inputs. For each byte, complementing both samples, taking the rounded-up average and complementing again gives the truncated average. This follows from 255 - ceil((510 - a - b)/2) = floor((a + b)/2). Keep the next row in this complemented state. Alternate register pairs so each new row is read once and survives the average. Handle odd heights explicitly and issue EMMS on the MMX path. The first inline formulation transferred MMX temporaries through a 96-byte stack frame on i386. Discarded before deployment. In the revised 16-wide loop the only data operands in memory are source and destination pixels.

## Reproduction

Use the same environment and configured FFmpeg tree as [the AVIO build](../avio/README.md), including Omega's Pentium III motion patch. Set LLVM_BIN and XODK_SDK. Choose a fresh output directory outside FFmpeg.

```sh
python p3make.py "$FFMPEG_XBOX" "$OUT"
cc -std=c17 -O3 -mmmx -msse p3test.c -o check
./check
cc -std=c17 -O3 -mmmx -msse -I"$FFMPEG_HOST" p3ff.c "$FFMPEG_HOST/libavcodec/hpeldsp.o" -o compare
./compare
```

The second test requires a native n9.1 generic hpeldsp.o compiled without x86asm. The tests passed 2,820,096 scalar comparisons with guards, negative strides and nonstandard sizes, all 65,536 unsigned byte pairs and 645,120 pixels against FFmpeg's HpelDSPContext. The build checks COFF exports and emits disassemblies. Link one object before libavcodec.a. The hardware case uses both.o. Separate copy and vertical objects support isolation. No SSE2 or later instructions are required. The code applies only in the existing SSE1 branch of FFmpeg's x86 dispatcher.

In the disk profile 404 reads of 128 KiB covered 50.5 MiB in the sampled region. An example file offset was 530602567, partway through a page. The file thread switched 10,955 times. Apply `python ../readahead/align.py STAGE` after disk.py. Keep the original buffered file, allocate at most one extra page and use the low 12 bits of the requested position to choose the first ring offset. One short read brings the file and the destination to the next page together. Keep the EOF and generation checks. For the additional host control copy disk-test.cpp alongside the transformed header and build with -DOMEGA_VERIFY_ALIGNED. All 56,000 random iterations and the smaller seek, error and transfer alignment cases passed.

## Original Xbox

See [the hot 570 pictures](motion-peak.csv) and [the 1,697-picture tail](motion-tail.csv) for matching images and SHA-256 identifiers. Same procedure and column definitions as [the disk study](../readahead/README.md). on_cadence counts exactly two refresh intervals between consecutive source pictures. All trials used the ordinary kernel with the display and audio probes, without OXOS. Only compare different rows at a common step.

| Configuration in order | Peak fps | Missing mixer audio in trial | Maximum read |
| --- | ---: | ---: | ---: |
| Disk + Lean | 27.824 | 1493 ms | 22 ms |
| Add 10-bit VLC | 29.105 | 597 ms | 27 ms |
| Also use both motion changes | 29.507 | 320 ms | 24 ms |
| Also align disk offsets and destinations | 29.974 | 0 ms | 13 ms |

The aligned run kept all 1,697 tail timestamps at 29.982 fps and held the hardest 570 at 99.27 percent CPU. Every image passed the HTTP factory guard. The linked instruction check verified 1,720 motion bytes and 48,026 coefficient decoder bytes outside relocations. Code layout, memory alignment and time variance can affect a single comparison. Only 654 of 1,696 intervals held exactly twice. The trial justifies further pacing work and a complete film run. It does not certify an encoding or establish generally faster HDD access.
