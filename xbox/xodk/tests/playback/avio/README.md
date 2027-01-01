# MPEG-4 movie AVIO experiment

The XODK player supplies FFmpeg n9.1 with its own seekable 65,536-byte AVIO context. Its build disables the file, pipe and cache protocols. An unknown protocol takes the MOV path intended to reduce network round trips. The demuxer compares the indexed positions of samples one second apart in different streams, ignores differences at least 8 MiB, doubles the largest remaining absolute difference, then grows the AVIO buffer permanently. On the Q3 Big Buck Bunny MP4 this yields 9,436,762 bytes. A refill uses the remaining capacity as one blocking read. The player can run out of queued audio during that call.

The optional patch keeps the original buffer only for a custom read-only context with standard seeking and 65,536-byte capacity. It keeps the MOV index and short-seek thresholds. It does not change native YouTube's nonseekable header context, alter timestamps, skip any packet or affect frame reconstruction. The policy may increase backward seeks on poorly interleaved files. Test sparse streams, network seeks and buffering before enabling it generally. A separate bounded callback remains useful for direct reads of large packets that bypass the AVIO buffer.

This is an application dependency experiment. The shared local and LAN stalls here do not establish a disk, FATX, kernel, network or SDK defect.

## Rebuild and link

Use Python 3.10+, an extracted XODK and LLVM, plus a completed n9.1 FFmpeg source build from the existing XODK player recipe. Set XODK_SDK to the extracted xodk directory and LLVM_BIN to the Windows LLVM tools directory. In PowerShell, define $ff as the built n9.1 source directory and $out as a disposable directory. From this recipe directory run

    python -B build.py $ff $out

This verifies the original source hash and exact patch, generates seek.c, compiles one i686 object and compares all exports against the stock object. Add $out/seek.o before libavformat.a in the lab link response, leaving the archive unchanged. Remove that object for control. Do not also link the archive with whole-archive. Two independent builds produced 18 matching global definitions and identical SHA-256 c9fd13973f9f013740aea46f21d226bcc0f961e26eabec4a3372aa50f52e2e14 with the tested toolchain. An earlier private equivalent had __FILE__ set to a local path and SHA-256 ee3e62677f62ef6a45638b3b032afb75c557538ac783018d87400157225679b5.

For an isolated source build the equivalent unified diff is mov-custom-avio.patch, relative to the FFmpeg source root. The recipe is for an unmodified seek.c. Apply the patch only in a fresh build tree if choosing this alternate route.

## Repeat offline

Set $hostFF to a native MinGW-w64 GCC n9.1 static build with the MOV demuxer. The local check used a minimal build plus libavformat, libavcodec and libavutil. Other configurations can need additional static libraries. $filmDir is a directory of supplied MP4s. $movie is the Q3 Big Buck Bunny 1280x720p30 Simple Profile MP4 with AAC and SHA-256 50059822588ea4d44d867676d9e1d976f9471f76954a8c926a6d6f811dd11beb. Use a different output folder from the Xbox build.

    python -B build.py --host $hostFF $test
    $movies=(Get-ChildItem $filmDir -Filter '*.mp4').FullName
    python -B compare.py $test $movies
    python -B compare.py $test $movies --seek-ms 577455
    python -B compare.py $test $movie --seek-ms 577455 --cap 65536
    & "$test/legacy.exe" $movie 0 0 > "$test/full.csv"
    & "$test/legacy.exe" $movie 0 577455 > "$test/peak.csv"
    python -B match.py $fullScreenBin "$test/full.csv"
    python -B match.py $hddSeekScreenBin "$test/peak.csv"
    python -B match.py $httpSeekScreenBin "$test/peak.csv"

The local host has file protocol enabled, so trace.c deliberately uses an unknown protocol with a custom FILE reader. It demuxes without opening a decoder or querying stream info. SHA-256 covers every returned packet's stream index, byte position, PTS, DTS, size, duration and flags as little-endian 64-bit integers followed by its payload. Side data and pixels are outside this test. The direct_bytes estimate sums successful callback payloads from requests larger than final AVIO capacity. Host timings are not Xbox performance evidence.

## Findings

films.csv and seek.csv contain all nine Q3, Q4 and Q5 films from Blender's Big Buck Bunny, Sintel and Tears of Steel. Packet identities matched in all nine full and nine postseek comparisons, with no additional underlying seeks. cap.csv tests the independent 64 KiB callback cap on B3. The original buffer retained 9,436,762 bytes even when capping individual reads. With both changes the retained buffer is 65,536 bytes, 40,894,464 bytes bypass the AVIO copy after seeking, and the same 4,427 packets reach EOF.

The independent physical FMO1 recordings used for matching are identified below. The CSVs only contain derived event statistics and no media. match.py compares the nearest large host request to each continuous scanout hold of at least six vblanks, excluding discontinuities from seeking. lag_frames is the host callback's previous video PTS minus the displayed PTS, in frames. A nearby match is evidence of timing correlation, not an Xbox I/O timestamp.

| Derived CSV | Input SHA-256 | Observations |
| --- | --- | --- |
| holds.csv | d9adc2ef95e093a19376ecb4299529ac564ceec371d1ddb255f422d2761c8d70 | All 63 nonzero-idle holds matched distinct requests within 0–4 frames. Five zero-idle holds were 21–37 frames away. |
| local.csv | 25a792fcc53828073c27804726be444d6c0ec821a0654030dc372c47c5f1e6a1 | All ten nonzero-idle postseek holds matched distinct requests within 0–3 frames. |
| http.csv | 668d8e0d7feb7c71e51b07aaeb8b1b3e9fc8ffdd12de1fb41f807246df816f4a | All ten postseek holds matched those same ten local requests within 0–3 frames. |

## Credits

FFmpeg n9.1 libavformat/seek.c is copyright Fabrice Bellard and FFmpeg contributors, LGPL-2.1-or-later. Preserve its notice, license and corresponding source whenever distributing a modified library. See the [upstream source](https://github.com/FFmpeg/FFmpeg/blob/master/libavformat/seek.c), [2015 index-buffer change](https://ffmpeg.org/pipermail/ffmpeg-cvslog/2015-July/091622.html) and [2023 interleaving discussion](https://ffmpeg.org/pipermail/ffmpeg-devel/2023-March/307919.html). The patch, replay helper and packet comparison are LGPL-2.1-or-later. The Omega screen log matcher is GPL-2.0-or-later. No video or binaries are included in this recipe.
