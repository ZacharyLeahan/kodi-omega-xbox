# Pairing H.264 U and V interpolation on Pentium III

This is an isolated decoder experiment. Keep the ordinary player's macroblock object until repeated physical runs establish an advantage.

FFmpeg predicts Cb and Cr from the same motion vector. Omega's [chroma generator](../../../player/pentium3-trial/chroma.py) already specializes the phase classes. A second call still repeats the dispatch, coefficient setup, function exit and often EMMS. [The generator here](build.py) emits one function with two independent eight-row walks. The second walk resets the source, destination, row count and horizontal history. It reuses constants, stride and phase. The direct integer put stays on SSE MOVLPS without touching MMX. All MMX paths issue one EMMS before returning. No function calls, C expressions or x87 operations intervene between U and V.

The gate sits in [FFmpeg n9.1 mc_dir_part](https://github.com/FFmpeg/FFmpeg/blob/n9.1/libavcodec/h264_mb.c) after the luma prediction and chroma address calculation. It requires an 8-bit 4:2:0 simple progressive slice, a square 16×16 luma prediction, no edge emulation and the selected width-eight callback. The same code covers a weighted second predictor written to FFmpeg's scratch area. Weighting still follows interpolation. With edge emulation the two planes reuse a single temporary buffer, so keep the original separate calls. Smaller partitions, complex slices, other pixel formats and unsupported operations keep the prior path. The tested horizontal and vertical gates do not relax source bounds or change the bitstream parser.

## Evidence and limits

* [Object code](report/code.csv) grows by 3,940 bytes for put alone and 7,712 bytes for put plus average. Clang 21.1.8 emitted the same instruction bytes and coefficient relocations in the native i686 standalone test and both target objects. It used 2,981 bytes for put and 3,163 for average. The test ran 16,384 two-plane cases against FFmpeg's scalar n9.1 functions, with positive and negative pitches, unaligned sources and destinations, random bytes, extrema, guards and an immediate x87 check.
* [The i686 integration test](macro.c) compared both actual replacement translation units against the control for 2,048 cases each. It stubs the unrelated luma operations, checks the chroma destination and guards, verifies which scalar callbacks were bypassed, and covers list 0, list 1, bidirectional average, implicit weighting, emulated boundaries, 16×8 partitions and complex slices at both 1,344 and 1,408 pitches.
* [The linked probe](report/linked.csv) replayed 1,024 macroblock pairs under Unicorn's Pentium III model with the XBE's actual qpel, chroma, weighting and edge tables. It compared full output planes and untouched reference storage. The fixture has no residual. For each of 64 phases on list 0 the paired list 1 phase is (11p+19) mod 64. Every phase appears once per list. This samples 64 of the 4,096 two-list combinations. The complex flag exercises the fallback, without constructing an interlaced video sequence.
* [Host decode](report/host.csv) matched all visible YUV digests for 6,788 pictures against the [dispatch controls](../dispatch/report/inputs.csv). The x64 host test runs the same selection gate with an independent C formula. The linked i686 checks exercise the assembly. Fast and normal modes each compare against their own control. Fast turns off loop filtering in the player and can reduce quality.
* [Phase-weighted work](report/work.csv) multiplies [eligible host requests](report/phases.csv) by [actual callback instruction counts](report/trace.csv). The two-digit columns are x then y. The local Bunny24 proxy saves about 209,825 helper instructions and 3,060 EMMS per picture. The local High proxy saves 106,961 and 1,410. Both figures exclude caller changes, instruction-cache pressure, branch misses, memory latency and other decoder work. The traces of the two-helper test and the packaged XBE matched. Model time has no hardware meaning.

| Path | List 0 | List 1 | Average | Implicit weighting |
| --- | ---: | ---: | ---: | ---: |
| Eligible 16×16 | +55.80 | +57.80 | +115.34 | +81.59 |
| Emulated boundary | −5 | −3 | −7 | −38 |
| 16×8 partitions | +2 | +6 | +10 | −68 |
| Complex | −8 | −8 | −22 | −24 |

The table is mean **instructions saved** across all 64 phases in the complete no-residual macroblock call. Negative entries are extra work outside the new helper. Weighted direct prediction spends 24 additional caller instructions. Never interpret the helper-only counts as end-to-end speedups.

## Reproduce

Run the [dispatch](../dispatch/RUN.md) and [Release](../release/README.md) prerequisites under Windows, with Python 3.11+, MinGW64 GCC, XODK 0.1.16-BETA, the configured Xbox FFmpeg source and LLVM on PATH. Use a fresh output directory each time. The offline check uses only Python. The build uses the completed private trial through fusion.py, with configure.py, chroma.py, cache.o, refc.obj and the prefetch subdirectory. Source hashes normalize CRLF. Executable section hashes must match even if timestamps or debug paths change the COFF file hash.

~~~powershell
$t = 'xbox/xodk/tests/playback'
$uv = "$t/uv"
python -B "$uv/check.py"
python -B "$uv/build.py" $trial ./uv-target
python -B "$uv/trace.py" ./uv-target/test.exe ./uv-target/trace.csv
python -B "$uv/host.py" $env:FFMPEG_HOST ./uv-host $clips $proxies
~~~

The trace scripts need Unicorn 2.1.4 and Capstone 5.0.6. Supply directories containing your local inputs in the host command. The harness skips absent files, rejects a changed file and never modifies media. It needs the same minimal MinGW64 n9.1 build as the dispatch replay. File hashes and packet limits are in the controls. The historical source credits and LGPL-2.1-or-later terms in the [Pentium III trial](../../../player/pentium3-trial/README.md) apply to these FFmpeg adaptations. Retain the original FFmpeg and x86inc notices. The integration and replay tools follow Omega's GPL-2.0-or-later license.

## RAM-only physical probe

Build the [spatial selector](../spatial/README.md) with both.o in its --pair slot. The name of the option comes from an earlier implicit-weighting experiment. Do not add its old pair.o to this probe. Recreate the [early 1,408-pitch runner](../early/README.md) on a fresh CPU-only stage through early/runner.patch. Use only that stage and this runner, omitting early prefetch objects. Replace the staged XboxMP4.cpp with the resulting uv-runner.cpp, compile all header consumers and require a matching [read-ahead ABI](../lifecycle/HTTP-ABI.md). Replace standalone fastcache.o and cache.o with the five objects in uv-sweep/objects.rsp. Keep fusion and the other decoder inputs fixed.

~~~powershell
python -B "$t/spatial/dispatch.py" --out ./uv-sweep --fastcache "$entropy/fastcache.o" --spatial "$spatial/spatial.o" --cache "$trial/cache.o" --pair ./uv-target/both.o
python -B "$uv/runner.py" "$stage/xbmc/cores/XboxMP4.cpp" ./uv-runner.cpp
python -B "$t/lifecycle/verify_http_abi.py" $exe --xbe $xbe --expect read-ahead
python -B "$uv/trace.py" $exe ./uv-target/linked-helpers.csv --xbe $xbe
python -B "$uv/linked.py" $exe $xbe ./uv-target/fixture.exe ./uv-target/linked.csv
~~~

[Probe identities](report/identity.txt), [source object mapping](report/dispatch.csv) and [ABI result](report/abi.txt) record the temporary image. Its isolated test shell retained the optional one-shot boot.utc correction and the fixed test clip hashing command. Neither hook is needed for decoding. Never include this runner in an ordinary build. It has no video presentation, audio or player clock.

Use the regular kernel without the profiler. Select 720p Fast. In the disposable title only, run.txt accepts check 115 1 0123, then timed 1100 0 01233210 in separate runs. Collect yt-res.log and h264.bin before another run. The four selectors are control, spatial B-skip, UV and spatial plus UV respectively. A shorter two-arm test can use 02 then 0220. The first command computes a rolling 32-bit signature for all visible planes of the prefix. The timed command omits that work. The scorer expects matching compressed packet and display-order identities **within** each run. It cannot attest a remote installation. Verify the installed XBE separately.

~~~powershell
python -B "$t/spatial/collect.py" Y72024fast 0123 ./check/yt-res.log ./check/h264.bin --checked --out ./signatures.json
python -B "$t/spatial/collect.py" Y72024fast 01233210 ./timed/yt-res.log ./timed/h264.bin --out ./times.json
python -B "$uv/uv_score.py" ./signatures.json ./times.json --out ./uv-results --xbe $xbe
~~~

Use Y72025fast for 25 fps. Supply --expect with the verified SHA-256 when using a separately rebuilt diagnostic. The output includes complete passes with drain, matched packet intervals without drain, the hardest one-source-second and 100-packet windows, and pairwise speed changes. Compare equal counts in forward and reverse order. A narrow gain inside the spread of repeats needs another independent run.
