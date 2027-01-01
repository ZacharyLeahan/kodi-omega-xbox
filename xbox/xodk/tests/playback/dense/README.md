# Paired signed run-level decoding on Pentium III

This is a private, optional MPEG-4 Part 2 experiment for Omega. Only the ordinary coded inter-block coefficient reader changes. The parser, motion compensation, transform, picture size, presentation settings and audio path remain in place. An Xbox decision needs a matched, unprofiled hardware comparison. These tables describe host correctness and work per block.

## Why this path

The earlier B3 OXOS profile put [1,591 of 6,011 samples](../vlc/README.md) in the original FFmpeg coefficient decoder. That includes code outside this candidate and predates the first signed table. The B3 and S3 Q3 one-second peaks in [workload.csv](../vlc/workload.csv) exceed 5.2 million coefficients per second. At 733 MHz a five-percentage-point CPU saving would take about seven cycles per coefficient if every peak symbol were eligible. This estimate motivated the experiment. The host comparison cannot establish that saving.

The [first signed C reader](../vlc/) already eliminates separate sign extraction and quantizer work for common tokens. Its i686 inner loop still repeatedly loads the source word, reloads reader and table state from the stack and tests several conditions per coefficient. The new reader keeps its cursor, scan address, block base, table base and word in registers. It processes up to two ordinary short tokens per source load. A complete long token or first escape ends the word. No speculative store can cross the last legal scan slot.

Inspect the actual target objects with the LLVM command below. For two consecutive short, nonterminal hits, Clang 21's vlc loop at COFF offsets 0xbdb0 through 0xbe10 traverses 98 bytes twice. Each trip loads the token's length, run and level separately. It spills the progress index to ESP+16, saves the source pointer at ESP+24, and reloads the destination, context and prefix pointer. The packed 32-bit load at 0x4644 in densepair feeds both MOVZX instructions from CH and CL after a full ECX write. A logical shift exposes the level without a second table access. No merge of a partial register into a wider dependency is required.

| Two uninterrupted ordinary stores | Instructions | Explicit reads | Explicit writes | Stack reads | Stack writes | Conditional branches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| vlc, two back edges | 58 | 20 | 6 | 8 | 4 | 6 |
| densepair, 0x4620 through 0x4685 | 36 | 9 | 2 | 4 | 0 | 3 |

These counts describe a favorable path in a single block. The complete traces below include prologues, ends, recovery and escapes. The extra instructions in the denser loop include an explicit bounds check. The data-dependent chain from source load to table index to variable shift remains a risk on a Pentium III.

## Reconstruction

Run in PowerShell from this directory on an x64 Windows host with 32-bit application support. Use Python 3.11 or newer, LLVM 21.1.8, the extracted XODK, and the configured Xbox FFmpeg n9.1 tree from the player recipe. Set LLVM_BIN and XODK_SDK as for [vlc](../vlc/README.md). Select new output directories outside both sources and the SDK. No network or console access is needed.

    python -B check.py
    python -B build.py $ff $obj

The first command validates the recorded tables. The second generates densepair.c and densepair.o in $obj and compares the source, COFF identity and global symbol sets. The expected object SHA-256 is 3322adc2c590b1dae6c1a8a61b02ade04fb9a85e24ffbdcdd481c2e3bb679b2d. Place that one object before libavcodec.a in a separate trial link, replacing vlc.o. Keep the matching motion and application objects unchanged. Never link both reader overrides together. Restore vlc.o for the paired control. The experimental object is independent of SDK installation and has no new helper dependencies.

For both disassemblies use a separate output and build the control objects too.

    python -B build.py $ff $controls --all
    & "$env:LLVM_BIN/llvm-objdump.exe" -M intel --disassemble-symbols=_xbox_inter_block "$controls/vlc.o" "$controls/densepair.o"

For a fresh host replay use MinGW-w64 GCC 16.2 and the H.264-only n9.1 build in the [host recipe](../vlc/README.md#replay-on-the-host) as $hostFF. This proof compiles the missing MPEG-4 objects into its new output tree. Install Unicorn 2.1.4 and Capstone 5.0.6 in the selected Python environment. The nine films must have the exact [input hashes](../vlc/inputs.csv). Use the generated VLC fixtures if already available. To create them in a fresh $tempFixtures folder from the reference 9.0.2 encoder and the B3 input, run the first two commands. The final command performs all gates, including the optional full-file replay.

    python -B ../vlc/verify.py $hostFF $tempFixtures $b3 --variant vlc --start-ms 598000
    python -B ../vlc/fixtures.py $tempFixtures --ffmpeg $encoder --variant vlc
    python -B proof.py $ff $hostFF $films $work --fixtures "$tempFixtures/synthetic" --full --time 8

Omit --full to validate only the selected movie windows and generated cases. Omit --time to skip timing. The entire replay uses private scratch files containing excerpts of the film bitstreams. Keep those outputs, object files, PE files and generated sources outside version control. Only text results and recipes belong here. [hashes.json](hashes.json) binds the real captures, independent coefficient tables and exact machine code consumed by the native verifier. The verifier rejects other inputs.

## Mechanics

* The generated densepair object uses the ordinary i386 cdecl stack and preserves EBX, ESI, EDI and EBP. EDI holds the bit position. EDX addresses the current scan slot. EBX and EBP hold the block and prefix row. ESI holds the current word. ECX packs bit count, run and signed level. EAX is scratch. These are integer instructions with no MMX or x87 transitions.
* A guarded unaligned four-byte load, BSWAP and shift position the first bit. At least 32 source bits must remain from the current bit position. Alignment costs at most seven bits in the loaded word, so at least 25 real bits are available. A primary lookup uses ten bits and can consume at most ten. The second lookup therefore has at least 15 real bits, enough even for the 13-bit secondary route. One refill decision covers the pair.
* A primary miss has zero length and a sentinel run of 64. The scan bound check diverts that token before dereferencing the scan entry. Subtracting the sentinel restores the exact prior position. Secondary lookup covers the 272 lowest signed 13-bit keys. A first escape requires the full eight-bit escape prefix, a fresh source guard and a complete signed code. The precomputed magnitude correction uses the canonical FFmpeg maximum level by run and last flag, multiplied by 2q or one for the MPEG quantizer row. Nested and later escapes stay with FFmpeg.
* A nonterminal token cannot store beyond index 62. A terminal token encodes a run bias of 192. The direct path removes the bias, requires an unsigned index of at most 63, stores the last coefficient and commits both cursors. Illegal crossings, short tails and unresolved symbols resume the original parser from the last committed coefficient and the first unresolved bit. The FFmpeg n9.1 translation unit already selects UNCHECKED_BITSTREAM_READER. Its normal input padding requirements remain in force. The direct path adds a stronger check for its own word loads.
* Each of 32 rows has 1,024 primary entries, 272 secondary entries and 256 correction slots. That is 6,208 bytes for one active row and 194 KiB total, an increase of 66 KiB over vlc. This spends memory to reduce dependent loads, at the cost of additional L1 pressure.

## Experimental history

All [instruction totals](report/counts.csv) cover the same 36,039 coded inter blocks, including C recovery. They exclude the host call-convention bridge, harness and one-time initialization. The stock wrapper specializes the original parser body for a coded inter block with fixed call-site flags. Its generated instruction count applies only to this harness. The earlier OXOS binary has a different layout.

| Arm | Change | i686 instructions | Conditional branches |
| --- | --- | ---: | ---: |
| stock | FFmpeg n9.1 original block body | 23,545,391 | 1,851,760 |
| vlc | Signed C table, 10-bit primary | 19,984,735 | 1,969,138 |
| twin | Prior two-lookup assembly control | 18,002,271 | 1,606,992 |
| dense10 | Refillable register loop in a separate helper | 19,442,813 | 1,947,796 |
| dense13 | Compact secondary lookup in the helper | 17,002,931 | 1,928,324 |
| densefront | Enter at block boundary and return to C on first miss | 17,142,425 | 1,792,224 |
| denseescape | Resolve first escapes inside the loop | 14,458,764 | 1,783,526 |
| densepair | Bound each reservoir to two primary tokens | 14,313,496 | 1,385,032 |

The first helper incurred 1,566,568 pushes and pops. Long-token recovery helped but still left over one million. Moving entry to the block boundary initially increased instruction count because an early escape abandoned the entire remaining suffix. First-escape handling recovered most of this loss. The last change trades more source loads for fewer variable shifts and branches. Denseescape uses fewer explicit reads than densepair and remains a useful alternative if memory latency dominates.

[Work by title](report/work.csv) accounts for 577,366 symbols. The final direct path resolves 532,299 of them and completes 222,778 pairs of short symbols. Recovery occurs in 2,852 blocks. Its independently predicted recovery count matches the executed call count in every movie sample. Compared with vlc, the final candidate removes 28.38% of dynamic instructions, 29.66% of conditional branches, 44.82% of explicit memory reads, 63.16% of explicit writes and 49.84% of ESP-relative memory instructions. Pushes and pops rise from 288,312 to 436,357. The memory columns use explicit Capstone operands, excluding LEA, NOP and implicit stack traffic. Cache misses, branch misses, bus activity, micro-ops and Pentium III cycles remain unmeasured.

The [modern i686 timing sample](report/times.csv) uses one untimed and 32 timed traversals of 4,096 blocks, eight runs with alternating arm order, and an unserialized TSC delta. The host median relative to vlc was 14.1% lower on B3, 0.7% higher on S3 and 7.5% lower on T3. Ranges overlap. CPU scheduling, different branch prediction and a different memory hierarchy limit this timing evidence. A 5% whole-player saving at the measured instruction reduction would require the affected reader to consume at least 17.6% of CPU time under an equal-cost assumption. Profile the actual candidate before drawing a conclusion.

## Correctness and scope

1. The [x64 checks](report/checks.csv) cover 540 synthetic frames, including q1, q31, B frames, packet partitioning, MPEG quantization, QPEL, interlacing and AC prediction, plus 468 movie frames around coefficient-rate peaks. The C model and the original FFmpeg decoder use the same generic IDCT. The independent codebook walk checks all 262,144 signed lookaheads and the first-escape correction against FFmpeg's canonical codewords. The final two-token schedule exists only in the i686 path.
2. The [whole-stream model check](report/full.csv) compares visible YUV SHA-256 and the per-frame timestamp, picture type and Adler-32 table digest against [the previous n9.1 reference](../vlc/full.csv). This checks 173,895 decoded x64 frames. Hardware IDCT, audio and display require separate validation. The reference and model host executable hashes for the selected-window gate were 5ef94c6738e65344360b4038ebe97a1d438963eb7a85d3ca19313e8df225cde6 and b12d66dddb8561af6c4badbba367ca8201bd7c5bb77dad04ab73da3ae686d012 respectively.
3. The native 32-bit verifier extracts the actual COFF routines and their reachable local helpers. It resolves the known table, fallback and log relocations and checks every other byte after linking. Error messages are counted instead of printed. The exact densepair initializer reproduces the 49,664 reference table slots. The i686 controls compare all 64 coefficients, last index, bit cursor, status, log count and trailing guards against the specialized original FFmpeg body. The test performs 12,822,016 directed cases per reader. Each of 32 rows covers 8,112 resolvable lookaheads with three coding modes, eight alignments and two leading-symbol states, plus 8,192 third-escape cases and 3,120 run and tail cases. The latter include the first illegal crossing and marker errors.
4. Real inter blocks come from every 73rd successful coded inter call in the [peak windows](report/windows.csv), capped at 4,096 per file. Keyframe preroll and decode lookahead can contribute blocks. These selected stress samples overrepresent the busiest windows. Each of the 36,039 records agreed with every native arm on the original destination, cursor and last index. Unicorn replays the same Win32 code paths for instruction counting and checks the native success result.
5. The 148-byte dense10 and 171-byte dense13 helper loops additionally pass 2,621,440 deterministic synthetic trials each with byte identity checks and x87 arithmetic after return. These tests apply only to those two predecessor helpers.

For an Xbox A/B keep the same image composition, decoder settings, media, kernel and observation level while changing only vlc.o to densepair.o. Check the B3 586 to 605 second interval, a moving scene and S3 or T3, then validate full playback. Compare distinct presentation receipts, cadence, mixer deficits, CPU and memory. A speed gain in an isolated host reader alone is insufficient for adoption.

## Attribution

Derived from the [Omega signed-reader experiment](../vlc/) and FFmpeg n9.1 libavcodec/mpeg4videodec.c, rl.c and h263data.c by Fabrice Bellard, Michael Niedermayer and FFmpeg contributors. The generated decoder retains its original copyright and LGPL-2.1-or-later notices. The new assembly and generation code carry the same license. Standalone Omega analysis tools carry the SPDX licenses in their headers. Preserve the matching sources and licenses with modified distributions. [Blender Studio](https://studio.blender.org/films/) supplied the original open films. This folder contains text recipes and aggregate test results only.
