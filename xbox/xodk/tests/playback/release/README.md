# Build the isolated playback candidate

This is the archived experiment. Use its recorded pre-integration revision or a local checkout of `ffd0db7ff7` for the old generated overlays. Applying those patches to the integrated player would apply changes twice. For new builds follow the [ordinary Release instructions](../../../../README.md#xodk-application).

[release.py](release.py) creates a private XODK Release build of one committed Omega revision. It never connects to the Xbox. It uses a new source tree, build directory and package, and leaves the installed SDK, normal build and working files alone. This experiment targets the 128 MiB machine. It enables the existing preference for 720p menus when supported by the console.

## Local inputs

Use Windows CPython 3.11 or later with Pillow, Git, CMake, Ninja and MinGW-w64 GCC and G++ with threads. Keep paths short and free of spaces. Use the Windows SDK and source from the [XODK application guide](../../../../README.md#xodk-application). Follow the [Pentium III prerequisites](../../../player/pentium3-trial/README.md#reproduction-on-windows) to set these absolute paths in PowerShell.

| Variable | Input |
| --- | --- |
| XODK_SDK and XODK_SOURCE | Windows v0.1.16-BETA and matching clean source with lwIP |
| CGLM_ROOT | Separate matching submodule when absent from XODK_SOURCE |
| SDL_SOURCE | For measured mode only, the matching SDL submodule when absent from XODK_SOURCE |
| LLVM_BIN and NASM_EXE | LLVM 21.1.8 bin directory and NASM 3.02 executable |
| FFMPEG_44 | The nine hashed files at FFmpeg n4.4 dc91b913 |
| FFMPEG_REF | Xbox-configured n9.1 reference with unmodified H.264 kernels and completed target objects. The Part 2 pair also needs Omega's original pentium3-motion.patch on the half-pixel input. |
| FFMPEG_PREFIX | Installed Xbox FFmpeg headers and four static libraries |
| KODI_XBOX_XSSH_PREFIX | Existing XSSH library and header directory |

Only source override paths are read from the supplied CMakeCache.txt. The [offline list](link.py) covers the twelve FetchContent dependencies. The cache must already contain compatible checked-out sources and the project's patches for fmt, crossguid, tinyxml and tinyxml2. CMake runs with downloads disabled. The build uses the SDK and installed libraries directly. It regenerates the trial objects, including historical FFmpeg assembly, from source.

[pins.json](pins.json) records the tested SDK, compiler binaries, library archives, selected inputs and code hashes. The installed FFmpeg archives differ from the archives inside the reference tree. Keep them separate. This recipe reproduces a build from known local prerequisites. It does not reconstruct the installed libraries from scratch or attest every header in the SDK. The generated manifest retains the observed inputs if a pin differs. Review that difference, repeat the relevant correctness tests and use a separate reviewed lock via `--pins` for an intentional toolchain comparison.

## Run

Run at the Omega root in the separately retained experimental checkout. Its historical revisions and locally prepared archives may be unavailable in a fresh clone of the integration branch. Replace the cache path if necessary. Use a new output directory for each invocation. The default revision is HEAD. To select an older *compatible* commit, pass `--rev` and the commit ID.

~~~powershell
$test = 'xbox/xodk/tests/playback/release'
$cache = 'xbox/build/x16/CMakeCache.txt'
python -B "$test/release.py" --deps-cache $cache --out xbox/build/playback-lab `
  --ring --lean --align --part2 --pace --priority --mode both --jobs 3
if ($LASTEXITCODE) { throw 'Playback replay failed' }
~~~

Use `--check-only` for staging and host validation without a full application build. Ordinary mode is the default. The optional selector mode adds height and decoder controls only to the RPC and XboxMP4 translation units. Both mode first builds the ordinary image and then uses Ninja dependencies for the selector comparison. All three choices exclude scanout and mixer counters. Normal Omega logging is retained. Every mode disables the global YouTube trace, physical-test and xemu entropy options. The recipe adds no lifecycle writes, clock adjustment hooks, temporary FTP commands or profiler samples.

Find each mode's `omega.exe` with symbols and `xiso/default.xbe` beside its packaged assets. Compare the full image hash with `manifest.json` before and after any isolated deployment. The manifest also identifies the commit, selected recipes, dependencies, generated kernels, symbolized executable and actual link checks. A successful build does not establish hardware performance.

## Measure instrumentation cost

For a matched pair, run the command twice at a fixed revision with identical feature options. Use `--mode ordinary` and then `--mode measured` with a different output directory. Neither image includes the selector. Only measured mode adds the [player counters](../meter/README.md), [vblank observer](../scanout/README.md) and [audio observers](../audio-observer/README.md). Their build checks the original GPU, APU and SDL mixer code against the SDK before linking the private replacements. Only three application files include Audit.h. The linker check requires the five observer symbols in the measured PE and their absence in the ordinary and selector builds.

Capture each pass independently under the regular kernel with the same display, file, start position, input sequence and warm-up. Compare visible frame timing and audio from the capture. Repeat in alternating order to expose cache and launch variation. Save the measured image's `Q:\screen.bin` after close and before the next launch. The trace has room for 24,000 source pictures and 65,536 flip records. The ordinary image leaves no trace and must be assessed externally. Keep profiler experiments separate from this pair.

The matched prototypes `03bb7ab2` and `5aad4d82` grew by only 4 KiB on disk. The counters increased statically preloaded XBE sections by **1,360 KiB**. Of that, 1,356 KiB was .data including zero fill and 4 KiB was .text. Use [footprint.py](footprint.py) with the ordinary and measured XBE paths in that order. It reads both files and reports SHA-256 identities and page-rounded section sizes. These are static image costs. Measure runtime allocations, free memory and timing independently. Both builds retain the SDK's original [unwind padding](../limited/SDK.md).

## Compare one feature at a time

The shared starting point replays queue-clean.patch, pace.patch, reserve.patch and coverage.patch in that order, plus the fast-cache CABAC, 32-byte prefetch, fused prediction, weighted prediction, transform and deblocking trial. The original pace.patch adjusts MPEG-2 presentation. The optional MP4 clock below is separate.

| Option | Effect | Control |
| --- | --- | --- |
| `--ring` | [Three fenced sets](../../../player/pentium3-trial/ring/README.md), with copy fallback | Omit for ordinary uploads |
| `--lean` | [Bound custom AVIO growth](../avio/README.md) with seek.o ahead of libavformat.a | Omit for the archive's behavior |
| `--disk` | [Overlap buffered local reads](../readahead/README.md) with decoding | Omit for synchronous local reads |
| `--align` | Enable disk read-ahead with 4 KiB cursor and storage alignment | Use only `--disk` for the unaligned reader |
| `--cap` | Cap fallback CFile reads at 64 KiB | Independent of AVIO allocation and the disk callback |
| `--part2` | Rebuild the [short VLC path](../vlc/README.md) and [paired SSE1 and MMX motion paths](../motion/README.md) | Omit for the archive decoder |
| `--pace` | [Schedule pictures](../pacing/README.md) against display blanks and gate the swap | Omit for the previous timed presenter |
| `--priority` | Lower the HD movie decoder thread priority, excluding native YouTube | Omit to keep default priorities |

For an independent Part 2 variant, omit `--part2` and pass `--replace mpeg4videodec.o path/to/candidate.o SHA256` or the equivalent for `hpeldsp_init.o`. The two flags may be repeated in the desired link order, once per member. Supply a previously verified full digest. The script copies the file, compares defined symbols with the corresponding installed archive member and requires actual i386 code in the final image. Recheck decoded pictures and seeking for each new implementation.

## Validation and limits

* The source snapshot reads only the selected Git tree. It runs the tracked prepare.py on its own copies, preserving both YouTube skin files, and embeds the selected revision and commit date. Uncommitted source edits are excluded.
* The i686 tests compare prediction, weighting, IDCT, deblocking and selected CABAC helpers with the scalar references. Optional checks exercise the ring, disk reader, alignment, motion arithmetic and display clock. The [dedicated alignment test](alignment.cpp) covers the actual 4 MiB and 128 KiB geometry, short reads, ring wrap, seeks beyond 4 GiB and EOF. The original 2039/333 stress fixture always uses the single-byte fallback.
* Ninja's compiler dependencies must point at the same HTTP and player headers for every relevant consumer. Rebuilding the entire graph once avoids the stale file factory behind [the shutdown investigation](../lifecycle/HTTP-ABI.md). The import, unwind, PE/XBE correspondence and HTTP allocation checks run on each package.
* A legacy build directory paired PE `b14263720d3135665aee4e239e2df733c0b62acb02f3f3e1e5897d418234edcb` with XBE `28336ee5a3fdd693f2c458838be2ac80a80aebd466b72be5726176e990e295c3`. The executable sections differ. The PE alone has a consistent plain 96-byte layout. Its symbols cannot identify the XBE. Exclude that pairing from evidence. The experiment keeps the 104-byte read-ahead layout for all HTTP users.
* [linked.py](linked.py) matches each supplied object's code sections and symbol offsets to the unstripped PE. It excludes only supported four-byte linker relocations. It does not compare their resolved targets, static tables or decoded video. A negative control using a different coefficient object failed on a non-relocated instruction. The manifest separates bytes checked and masked.
* [Image identities](images.csv) separate the prototype graph and its dependency-driven relinks from the fully staged rebuild. The prototypes started at 050dfe3585 with the later changes applied as isolated trial inputs. Each combined candidate matched 355,473 code bytes and 161 symbol locations across 14 inputs, with 11,776 relocation bytes excluded. This count covers the linked decoder, AVIO and binder code. The measured build checks its three observer objects separately. Installed image IDs and hardware results must remain separate. A new commit or tool path can change image hashes.

Keep the [FFmpeg and x264 attribution](../../../player/pentium3-trial/README.md) and the [MIT XODK binder notice](../../../player/pentium3-trial/ring/bind.cpp) with their sources. The FFmpeg adaptations retain LGPL-2.1-or-later terms and x86inc retains its ISC notice. The Omega integration and harness use GPL-2.0-or-later. This directory contains no game, movie, library archive or XBE.
