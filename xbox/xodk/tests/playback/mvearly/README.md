# Early MPEG-4 reference prefetch on the original Xbox

Use the signed 10-bit MPEG-4 decoder as the control. Hold the HpelDSP replacement, file reader, display, kernel and application settings fixed. Start with the no-prefetch control, then try smart and allmb. Wave tests whether spreading the requests across the six residual blocks matters. Keep the existing release configuration until the console demonstrates a repeatable win.

The kit contains source transforms and offline evidence. It changes the MPEG-4 Part 2 path using FFmpeg's H263DecContext. Standalone H.263, H.264, MPEG-1 and MPEG-2 keep their existing behavior. The experiment does not change motion compensation, dequantization, frame scheduling, pixel format, GPU texture ownership or reference layout.

## Link one row before libavcodec.a

| Test | Decoder object | Motion object | HpelDSP object | Purpose |
|---|---|---|---|---|
| Stock prefetch | vlc.o | use archive | both.o | Existing signed 10-bit control |
| Disabled | vlc.o | mv-off.o | both.o | Cost of FFmpeg's two estimated prefetch calls |
| Smart | mv-smart.o | mv-off.o | both.o | Favor newly reached cache lines on coded MBs |
| All inter | mv-allmb.o | mv-off.o | both.o | Also cover known skip vectors and no-residual inter MBs |
| Wave | mv-wave.o | mv-off.o | both.o | Distribute full hints before the corresponding coefficients |
| Full | mv-frame.o | mv-off.o | both.o | Issue the full set before residuals |
| Luma | mv-luma.o | mv-off.o | both.o | Isolate Y traffic |
| Leading lines | mv-fresh.o | mv-off.o | both.o | Disable the large-motion exception in smart |

Here MB means macroblock. Each early object replaces vlc.o and contains exactly the same signed lookup table and fallback for longer codes. Do not link a second MPEG-4 decoder object. The upstream archive stays unchanged. mv-off.o replaces mpegvideo_motion.o and bypasses the original speculative prefetch only for MPEG-4. The archive remains the sole provider in the stock control. Per-MB validation variants y, full, thin and split correspond to luma, frame, alternating rows and wave. They provide simpler controls at the cost of repeating the full buffer checks.

The physical A/B target is the same local Q3 encode and source interval. B586 and S829 are costly credit rolls. T468, S384, B79 and B433 exercise substantially different motion. Compare first-pass and repeated trials in alternating order, accounting for startup separately. Check source-frame identities at scanout, wall time, audio gaps, decode deadlines, available memory and failed seeks. A pass paced to source FPS can hide headroom. Use matched CPU samples or a diagnostic unpaced pass separately. Confirm any winner on a regular-kernel release with no instrumentation before drawing a conclusion.

Run the offline link check on each **unstripped** PE. Supply the expected decoder, motion and HpelDSP objects, including the original archive member for the stock control.

~~~powershell
python -B verify_link.py $pe "$env:MV_OBJS/mv-smart.o" "$env:MV_OBJS/mv-off.o" $both
python -B verify_link.py $baseline "$root/vlc/vlc.o" "$env:FFMPEG_REF/libavcodec/mpegvideo_motion.o" $both
~~~

This tool matches all nonrelocated .text bytes in each expected i386 COFF object against the corresponding PE span and prints its SHA-256. It skips only four-byte DIR32 and REL32 operands. It requires a single text section and unique named anchors. It does not prove what the loader ran. Retain the exact XBE hash and deployment evidence separately. The historical control PE passed for the following inputs.

| Artifact | SHA-256 |
|---|---|
| PE before stripping | cdaa3494030d73ee6c184a4bfa1a162f755b2a267e2d5309f05ee0b3b8e9c3d3 |
| vlc.o | 4d17526fa95980625f68d9b4bfc847ab27216ea7417f8d6410675980230a2125 |
| mpegvideo_motion.o | d7b2cb388346acb0f9abf898af8de69beca7859f79466cdb30929c174e5521e7 |
| both.o | cb93c02bb47085a377ec2b486b11bac202a01f678c987be292491af1357f265b |

The wrong decoder and wrong motion object each failed independently.

## Placement and safety

In FFmpeg n9.1 mpeg4_decode_mb finishes reading P motion vectors before decoding the six coefficient blocks. The same vectors and the previous picture are consumed later in ff_mpv_motion, after the residual VLC reads. Stock prefetch_motion estimates a luma position four macroblocks away and issues four luma and two chroma hints with a 64-byte-line assumption. The older OXOS profile oxB3peak had 28 of 6,011 PC samples in ff_prefetch_mmxext and 103 in ff_mpv_motion. Of the motion samples, 25 fell between 0x00f574c5 and 0x00f5758a in the estimate and call setup region. Together with the prefetch function that is 53 of 6,011 samples or about 0.88%, including shared setup instructions. Those counts establish actual execution of PREFETCHT0 on that build. They do not quantify the memory latency hidden by the hints.

The new path targets the **rightmost required sample** of each predicted row, including the extra interpolation column when needed. An adjacent left line is frequently already in the preceding predictor. The requested rows are the first 16 Y and 8 each U and V. Extra interpolation rows are checked for validity but left for the decoder. Smart and allmb suppress a likely reuse when the rightmost sample lands at byte 16 or later in a 32-byte Y line, or byte 8 or later on U. V follows U's decision. At a displacement of eight pixels or more on either axis, they issue the full set. Only hints are suppressed. Wave issues 4, 4, 4, 4, 8 and 8 hints before the respective block tests. The same coded flags, coefficient routine, error returns and block indices are preserved. There is no new display or audio work.

- Decode is eligible only on the ordinary software, progressive, full-resolution, forward 16x16 half-pel P route. Active threading, unsupported geometry, OBMC, GMC and quarter-pel paths get no extra hints. Separate studio and partitioned callbacks stay intact.
- h263dec.c calls ff_mpv_frame_start once per picture before invoking the MB reader. The selected reference remains live throughout this interval. The first MB validates AVFrame geometry, format, data and pitches against both working views, plus owner spans using integer bounds before address arithmetic. It accepts separate FFmpeg plane buffers or one shared allocation. Positive pitches are limited to 32,768, dimensions to 8,192. Active planes must fit through their last visible byte.
- The frame variants use the existing decode_mb callback as the validation marker. The direct callback is installed only after a successful check. The wrapper clears it on entry and on all returns, including errors, before the next packet can reuse an address. There are no cached picture pointers, new private context fields, global runtime state or cross-frame hint queues. The recipe pins the n9.1 sources establishing this contract.
- Every MB checks displacement, visible luma footprint and, when targeted, the independently rounded chroma footprint. A failed guard falls back to the original decoding sequence without extra hints. The emulated-edge machinery remains responsible for out-of-frame prediction. No hint is formed from a speculative next-MB address. The Xbox compiler emits only SSE1 PREFETCHT0 for the new requests.

## Reproduction

Use Python 3.10+, the supplied Omega FFmpeg n9.1 XODK tree, LLVM 21.1.8 and the sibling signed VLC recipe. Set LLVM_BIN to the LLVM bin directory, XODK_SDK to the SDK root and FFMPEG_REF to the configured Xbox FFmpeg root. MV_VLC is the directory containing the playback lab's vlc/build.py and host.py. Run these PowerShell commands from this kit. Use a fresh output folder outside the SDK and source trees.

~~~powershell
$root = Join-Path $PWD 'out'
$env:MV_SHORT = "$root/vlc/short.c"
$env:MV_OBJS = "$root/objects"
$env:MV_OUT = "$root/native"
python -B "$env:MV_VLC/build.py" "$env:FFMPEG_REF" "$root/vlc" --variant vlc
python -B make_mv.py "$env:FFMPEG_REF" "$env:MV_SHORT" "$env:MV_OBJS"
python -B bounds.py
~~~

Pass --mode smart, --mode allmb or --mode off to build an individual object. The complete command checks generated source digests, COFF symbol sets, instruction counts and [reference object identities](variants.json). Only a deliberate compiler change warrants --allow-new-compiler. Preserve the new identity and repeat validation if used.

For the offline film checks also supply MinGW gcc, FFMPEG_HOST pointing to the lab's static n9.1 host libraries, MV_MOVIES pointing to the three Q3 MP4s listed in vlc/inputs.csv and MV_FIXTURES pointing to the nine generated MP4s from vlc/fixtures.py. No network or console is used. The trace, analysis and audit scripts run in order. Keep the large local motion traces and media outside any published artifacts.

~~~powershell
python -B identity.py
python -B trace.py build all
python -B lines.py
python -B check_lines.py
python -B audit.py build
python -B regress.py build check
python -B identity.py --summary
~~~

Trace and audit use the same 11 fixed Q3 windows. Regression compares all 20 cases to the unmodified host decoder. Signed VLC with stock prefetch, disabled hints and each early variant are separate host processes. Host CPU dispatch is forced to generic in the original harness. This validates the decode results and fallback behavior. Stock Xbox timing requires the actual console.

## Attribution

Design inspiration comes from Han Chen, *Scalable and Ultra-High Resolution MPEG Video Delivery on Tiled Displays*, Princeton University, November 2003, sections 3.4.1 and 3.4.2, printed pages 49 to 54. The historical MPEG-2 experiments used a 933 MHz Pentium III PC and a different decoder and display path. The interleaved layout and scheduling ideas are evaluated separately here. No source code or figures were imported from the dissertation.

The generated sources retain FFmpeg's original LGPL-2.1-or-later notices for Fabrice Bellard, Michael Niedermayer and contributors. The recipe, original test code and modifications are supplied under the same license. Use the existing Omega FFmpeg and signed VLC attribution and distribution terms for complete builds. The film windows use local benchmark encodes of the Blender Foundation open movies *Big Buck Bunny*, *Sintel* and *Tears of Steel*. This kit includes no media.

See [measurements and caveats](RESULTS.md).
