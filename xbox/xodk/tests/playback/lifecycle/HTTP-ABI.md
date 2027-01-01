# Check the staged HTTP reader before running an XBE

Use Python 3.9 or later and LLVM 21's llvm-objdump. This read-only test runs on the development machine. Pass the linked PE with its COFF symbols and the packaged XBE. No console, network or media is needed. With llvm-objdump on PATH, run the following from the directory holding the script.

~~~sh
python -B verify_http_abi.py build/movie.exe --xbe build/movie.xbe --expect read-ahead
python -B verify_http_abi.py build/ordinary.exe --xbe build/ordinary.xbe --expect plain
~~~

Substitute the actual file paths. Set `LLVM_OBJDUMP` or pass `--objdump` to use a specific executable. Omit `--expect` to accept either consistent layout. Omit `--xbe` for a PE-only check during linking. A zero exit code means the recognized allocation and implementation agree. Any mismatch, missing symbol, unfamiliar layout, unknown instruction pattern or tool failure returns nonzero. With `--xbe`, the check also compares the PE's complete virtual .text bytes at the linked address against the XBE code section. Keep the separate full XBE hash in the run manifest. This check does not cover non-code sections.

## What went wrong

The 32-bit Release HTTP loader in the ordinary build takes 96 bytes. The read-ahead version takes 104 bytes, moves the descriptor from offset 4 to 12 and puts a nullable owning pointer at offset 4. An old file factory allocates 96 bytes, constructs the previous layout inline and writes a descriptor value of −1 at offset 4. The new destructor interprets that nonzero value as a reader pointer. This mismatch affects even an object created only for a file status check. During playback shutdown the video database can ask for a modification date through the HTTP file factory, including for the synthetic YouTube path.

Build a coherent source stage and let the normal dependency graph rebuild all consumers. If relinking selected objects, compile `filesystem/FileFactory.cpp`, `filesystem/CurlFile.cpp` and `filesystem/XboxHttpFile.cpp` beside the same staged `XboxHttpFile.h`. These sources use quoted includes, so adding a staged include directory ahead of the normal -I list alone can still select the old header next to the original source. Verify the final image again. The check is specific to the i686 XODK Release build and its current compiler and layouts. Revalidate the recognized instructions and sizes if the reader class, optimizer or toolchain changes.

## Regression cases

With matching XBE code sections, uBase and yt-base passed the plain check. uSmooth, uRelease and cBankRingFusionClean passed the read-ahead check. probeClean0, probeCleanTile and probeEndStrip failed with a plain 96-byte factory and a 104-byte read-ahead implementation. Pairing the uSmooth PE with the cBankRingFusionClean XBE failed the code identity check. These are archived build labels. The program needs no particular filename. A passing ABI check cannot establish shutdown reliability or GPU correctness on hardware.
