# Optional Xbox frame flip observer

This diagnostic records when XODK actually programs the NV2A display start address for a queued picture. It works for uploaded and borrowed decoder planes. Use it in a separate profiling build and keep the normal release unmodified. It reads no pixels and does not prove what a capture adapter or monitor received.

## Reproduce

Use Python 3.11+, LLVM 21.1.8 and an x86-64 GCC or Clang host compiler. Set `XODK_SOURCE` to a clean [XODK source checkout at 95f3df3f](https://github.com/kooscode/xodk/tree/95f3df3fa0dda94e9c685883062b5909cacb977c), `XODK_SDK` to the Windows v0.1.16-BETA xodk directory and `LLVM_BIN` to the LLVM tools directory. Run from this folder. Pick a disposable output directory.

~~~sh
python -B build.py --test --out out
python -B build.py --out out
~~~

Use `--cxx` to select a host compiler for the first command. The second command verifies the archive and source hash, extracts the SDK interrupt object in memory, then reproduces all ten original code sections and their COFF relocation targets. It patches only a local copy of [interrupts.cpp](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/graphics/gpu/interrupts.cpp). It explicitly preserves the compiler's four inlined copies of HandleVerticalBlank. Only the service routine and the five bodies containing the VBlank handler may change. The checks require unchanged external calls and four other functions unchanged byte for byte. The disassembly is saved in `out/observed.disasm`.

Link `out/interrupts.o` **before** the static `libxodk.a` without whole-archive or duplicate-definition overrides. It supplies all seven existing public definitions in the original interrupt object plus two cdecl functions. Check the final PE contains `_omega_next_frame` and `_omega_frame_vblank` using llvm-nm. No SDK file is modified. The staged translation unit retains the source's copyright lines and MIT license. See [LICENSE-XODK.txt](LICENSE-XODK.txt).

## Correlate the single render thread

Declare the two functions in the diagnostic application. At the last successful video draw to the current back buffer, remember its source ID and PTS. A redraw can have the same source ID. If another draw replaces it before swap, only the final draw qualifies. Record no movie ID for a GUI-only frame. Around the real SDL swap, use the following shape.

~~~cpp
extern "C" unsigned omega_next_frame();
extern "C" unsigned omega_frame_vblank(unsigned serial);

const unsigned before = omega_next_frame();
const bool swapped = SDL_GL_SwapWindow(window);
const unsigned after = omega_next_frame();
const unsigned submitted = swapped && before && after == before + 1u ? before : 0u;
~~~

Save the nonzero submitted serial with the source ID. Rejected or unrendered swaps receive no credit, and a rejected swap must not carry an old picture tag into later GUI activity. Do not insert extra fences or swaps for observation. While the same GPU session is still running, look up each serial with `omega_frame_vblank(serial)`. A nonzero return is the XODK vertical blank counter on which that frame was selected. Zero means unconfirmed, including a pending last picture. If necessary, allow a bounded time for outstanding flips before the final read. Release locks before that wait. Preserve raw counts of successful draws, accepted swaps, confirmed flips, unmatched events and repeated source IDs. Only distinct confirmed source pictures count toward visible throughput. The ordinal is a vertical blank counter, so measure actual durations independently.

## FIFO and lifetime

* [FinishEngineFrame](https://github.com/kooscode/xodk/blob/95f3df3fa0dda94e9c685883062b5909cacb977c/src/graphics/gpu/framebuffers.cpp) increments framesFinished after pushing one frame. A failed swap can leave it unchanged. There must be only one submitting thread, and no intervening swap between snapshots. Single-buffer mode has no queued flip and always returns zero.
* On a real queued PCRTC_START write the interrupt stores a receipt for framesShown + 1, the next vertical blank, the FIFO slot and the framebuffer index. The interrupt can precede the CPU's framesFinished increment. The deferred handler consumes the receipt immediately after framesShown advances. A slot, index, blank or serial mismatch invalidates the entry. A poll-only dequeue or a debug screen cannot synthesize a flip.
* The ISR/DPC additions are integer loads, stores and comparisons. There is no new allocation, I/O, lock, wait, floating-point operation or logging in the interrupt. Every entry contains only serial and vertical blank. It is published with release stores and read with acquire loads, validating the full serial twice. The ring uses 512 KiB of BSS plus four receipt words and alignment. It covers the last 65,536 dequeued frames, about 18.2 minutes at 60 swaps/s including GUI swaps. The host test covers FIFO order, polled and mismatched receipts, single buffering, stale entries, ring wrap and restart.
* Use a single initialized display session per run. Do not combine serials across reinitialization or 32-bit counter wrap. This measures register writes paired with queue retirement. A GPU fence alone only proves earlier GPU work completed. Corroborate on an independent clean HDMI recording and measure the observer's overhead on matched content.
