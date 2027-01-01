# Xbox playback in a 64 MiB xemu guest

The 64 MiB experiment keeps extra video packets compressed while AAC fills a modest audio queue. It also gives each decoded picture a reusable, page-backed YUV allocation. It leaves the dashboard, Xbox SDK, upstream FFmpeg and the default player untouched. The [measurements](cases.csv) cover local files in an isolated emulator. They establish memory and lifecycle behavior. A physical console test is still required for playback speed, audio quality and TV output.

## Matched experiments

Each row below starts from a new copy of the same disk snapshot and runs eight movies in the same order on a single boot. The supplied XODK converter generated the images normally. None of these rows used the earlier metadata preload reduction. The guest reported 16,384 physical pages and **720×480 output**. The video inputs range from 1024×432 to 1280×720. The app recorded one successful handoff to the renderer for every picture in each continuous clip. Four Stop tests intentionally interrupted playback.

| Experiment | Lowest free KiB for 720p30 EOF | Lowest free KiB across eight | SDL empty transitions on four EOF runs | All eight | EOF handoffs |
|---|---:|---:|---:|---:|---:|
| Compact control, stock64 | 456 | 368 | Unmeasured | Unmeasured | 2040/2040 |
| Compact control with empty counter, stockGaps64 | 68 | 68 | 121 | 158 | 2040/2040 |
| Pages and 167 ms audio, lead64 | 2504 | 2264 | 53 | 60 | 2040/2040 |
| Default allocator and 333 ms audio, packets64 | 1696 | 1516 | 3 | 3 | 2040/2040 |
| Pages and 333 ms audio, lead264 | 1988 | 1940 | 0 | 0 | 2040/2040 |

**Prioritize compressed lookahead.** On its own it eliminated most of the sampled empty transitions and allowed the 720p30 Baseline worker to keep two decoded pictures instead of three. The pool improved the worst observed margin across the eight runs by 424 KiB. In the 1280×536 Part 2 EOF comparison the default allocator actually had 2,240 KiB free at its low, 176 KiB more than the pool. More boots are needed to isolate that smaller effect from allocator history. The instrumented control consumed 6,637 image pages. The combined trial consumed 6,638.

The second control added one exit record for the existing underrun count. The free-memory variation between control boots is material. Neither difference between two boots nor a single start-to-finish delta establishes a memory leak. The low sample is the lowest kernel free-memory reading after a video packet decode on the worker, rounded to KiB. It can miss brief minima elsewhere. The audio counter increments when the running SDL input queue becomes empty before all audio is submitted. It cannot measure audible HDMI dropouts. xemu scheduling can change these counts.

| Input at natural EOF | Pictures | Compact control, KiB / empty | 167 ms, KiB / empty | 333 ms, KiB / empty |
|---|---:|---:|---:|---:|
| 1280×536 Baseline AVC, 24 fps | 480 | 3832 / 15 | 4808 / 7 | 4312 / 0 |
| 1280×720 Baseline AVC, 30 fps | 600 | 68 / 43 | 2504 / 14 | 1988 / 0 |
| 1024×432 High AVC with B pictures, 24 fps | 480 | 3476 / 53 | 4172 / 25 | 4104 / 0 |
| 1280×536 MPEG-4 Part 2 Q4, 24 fps | 480 | 2244 / 10 | 2500 / 7 | 2064 / 0 |

### What changed

* **Compressed lookahead.** The original queue reads audio and video in file order. At 30 fps a 1280×720 decoded frame consumes 1,417,152 bytes before rounding to pages. Decoding a third picture to reach more audio is expensive. The new worker moves references to compressed packets into a 16-slot FIFO. It ordinarily decodes another picture only while fewer than two are pending across the worker and renderer. Codec reference pictures and reorder buffers are separate. The worker requests 250 ms of startup audio and 333 ms at high water. It gives audio refill priority when the queue falls below half of that and a picture is already held. The FIFO stops reading after 384 KiB or 16 packets. A final packet can cross the byte threshold. The largest observed payload in the matched run was 435,913 bytes. Packet structures, side data and audio storage are additional costs.
* **Picture storage.** FFmpeg already pools allocations per plane. This experiment uses its public get_buffer2 and AVBufferPool APIs to return one page-aligned reservation for all three YUV420P planes per picture. It preserves the codec's required alignment, keeps one reference-counted allocation live for clones and releases the reservation after the last user. The mapping is contiguous in virtual addresses only. The existing GL texture upload remains. The callback does not request lower-quality decoding, disable loop filtering or discard non-reference frames.
* **Limits.** The combined 333 ms trial requires a drive-letter path, a known 64 MiB title budget, a single-worker H.264 or MPEG-4 Part 2 software decoder with DR1 and no existing custom buffer callback. The packet path additionally requires audio, at least 640 pixels of width, at most 31 fps and at most two reported delayed pictures at open. The earlier 167 ms and packets-only experiments used a broader non-YouTube file guard. Only local media was tested. MPEG-2 follows a separate player. A seek drops staged packets before decoder flush. Demux EOF drains staged packets and pending presentation before codec flush. Stop frees queued packets and pooled pages. This is a diagnostic candidate. Sparse interleaving, corrupt files, format changes, subtitles and different menu launch contexts require additional coverage.

### Why the page pool alone was insufficient

The earlier paired **pressure64** and **pages64** runs used the same experimental preload reduction of 364 pages on both images. They form a separate comparison. Across the seven opens the page-backed pool made 1,883 requests, allocated 22 pictures and released all 22. No fallback or kernel allocation errors were reported. The 720p30 Baseline EOF low rose from 1,820 to 2,484 KiB. The 720p24 Part 2 Stop low fell from 2,036 to 1,740 KiB. A larger reserve for the whole workload did not follow from changing the allocator alone.

### Sustained playback and controls

The **soak64** boot of the 333 ms build ran a 96-second, 1280×536 Baseline AVC chart at 24 source fps. It decoded and handed off all 2,304 pictures, allocated and released two picture buffers and sampled at least 4,848 KiB free. The same guest then tested seeks while paused and Stop from pause on Part 2, High AVC and Baseline AVC. A four-minute Baseline file supplied a bookmark beyond the application's three-minute threshold. The guest database recorded 193.984 seconds. The media RPC opened the file from the beginning, so the harness explicitly sought to the saved database value. The first draw was at 194.000 s. This verifies persistence and an explicit return to the saved point. Automatic resume through this RPC is unverified. A second continuous 20-second chart finished 480/480. Across the seven opens all eleven first draws were within 25 ms of their requested media times, including reverse seeks during pause. These differences describe where the seeks landed. They do not measure the wait for a picture. All seven returned to Home with no sampled SDL empty transition or recorded late or overflow discard.

The **guard128** boot used the same XBE in a 128 MiB guest. It bypassed the page pool and compressed queue on all four opens. Three Stop tests and a 720p24 High AVC natural end passed the lifecycle checks. That High run reported 480/480 handoffs and 165 SDL empty transitions. A lifecycle pass is independent of uninterrupted sound or realtime playback. The corresponding High-profile host test used six picture buffers. At the Xbox test pitch, six full-height pictures alone would cost about 8.1 MiB before GL textures, audio and other decoder state. The 64 MiB 720p Baseline result cannot establish support for that High stream.

**Repeatability matters.** In **fresh64** the 60-second 720p30 Baseline chart reached 1,800/1,800 with a 2,156 KiB low and one sampled empty transition. The next four replay, seek and EOF checks passed. In **repeat64** the same executable passed 12 alternating pause, resume, seek and Stop cycles on a single boot, followed by 600/600 full-height and 480/480 cropped chart handoffs. Its lowest worker sample was 1,500 KiB. The 14 opens recorded 15 empty transitions in total, including eight in the 720p30 EOF run. Home still responded after the sequence. The zero in the first matched run did not generalize.

**Five minutes of source material on one boot.** In **marathon64**, the 240-second 1280×536 Baseline chart at 24 source fps reached 5,760/5,760 with a 3,964 KiB worker low. A 60-second 1280×720 Baseline chart at 30 source fps followed with 1,800/1,800 and a 2,208 KiB low. Each reached natural EOF, returned to idle Home, allocated and released two picture buffers, and recorded zero empty transitions and zero late or overflow discards. The player returned to Home between clips. This was a memory and control test at SD output with a synthetic chart.

**Return to Favourites.** In [menu64](menu.csv) the harness opened Favourites (10060) and started a local chart via the media RPC while that window was active. After pause, resume and a seek to 9,000 ms, the first AVC draw landed at 9,000 ms. Stop returned from fullscreen (12005) to idle Favourites. Back returned to Home (10000). Reopening Favourites and playing Part 2 to natural EOF also returned to Favourites, then Back reached Home. Part 2 handed off all 480 pictures, but worker memory fell to 1,144 KiB free. This checks application window state. The optional emulator screen dump failed, so these observations cannot rule out a stale displayed frame.

**Across six 64 MiB boots** the same combined 333 ms executable (`61b87ec34444d3e5cbece38142c996f9a13ca88d714255c9a0fb9a0ebb189dfe`) passed 38 lifecycle cases with 32 seeks. The 14 natural ends totalled 16,704/16,704 renderer handoffs. The pool handled 20,905 requests with 112 new picture allocations and 112 releases. The six boots recorded 16 audio-empty transitions in total. The small margin in Favourites and the variation between boots are reasons to keep this opt-in.

The [boot summary](boots.csv) records per-boot guest memory, starts, handoffs and releases. The [individual measurements](cases.csv) retain per-open seek PTS, pool activity, checksums and XBE identity. An empty cell means the counter was not installed or the event was inapplicable. The lifecycle field tests control and closure behavior independently of desktop checksum agreement and sound continuity.

### MPEG-4 IDCT control

The **hash64** diagnostic hashed every visible decoded Y, U and V row in order on the guest. All four AVC streams agreed with desktop FFmpeg, including the 720p30 stream. The 1280×536 Part 2 stream gave a different value. The checksum build counted four SDL empty transitions on that stream. Its instrumentation touches every decoded pixel, so this run is reserved for correctness.

To isolate the difference, **reference64** reopened the exact same Part 2 file three times on one boot. This build used the compact control's picture queue and FFmpeg's unmodified default frame allocator. Only the requested inverse DCT changed. The port's `libavcodec/x86/idctdsp_init.c` selects its legacy MMX implementation for MPEG-4 under AUTO. The FF_IDCT_SIMPLE request bypasses that choice. All four comparisons covered 480 decoded and handed-off pictures.

| Frame allocator and queue | IDCT request | Visible YUV Adler-32 |
|---|---|---|
| FFmpeg default, compact | AUTO | `469893f4` |
| FFmpeg default, compact | SIMPLE | `c2719d74` |
| FFmpeg default, compact, reopen | AUTO | `469893f4` |
| Page pool, 333 ms queue | AUTO | `469893f4` |

Desktop FFmpeg produced `c2719d74`. The new allocator and queue agree with the existing Xbox reference at the same IDCT policy. The table does not establish bit equality between the Xbox and desktop implementations. [Recorded target values](idct-match.json) are pinned to that fixture. In the per-open CSV, desktop_equal retains the original failed desktop comparison. console_reference_equal compares the Part 2 checksum with the matching Xbox IDCT. A checksum case requires the matching decoder reference as well as the lifecycle checks.

To replicate, build a separate scratch stage with only the control and [reference patch](reference.patch). Copy [ReferenceDigest.inc](ReferenceDigest.inc) beside XboxMP4.cpp and run **widep** three times to EOF, then **wide** once. The reference helper intentionally alternates the IDCT request on successive Part 2 opens in this single-worker test only. Run the log checker with `--mode reference`. The combined checksum title uses `--mode checksum` instead.

## Reproduction

Use the repository's **XODK playback lab** on an isolated scratch source tree. The patches below are for the instrumented copy path only. They depend on the timed queue and lifecycle markers. The [standalone patch](clean/README.md) targets the uSmooth stage without markers. Do not apply the experiments to desktop Kodi or an installed title.

All measured cases used xemu SHA-256 `440b66ce03462360147333d5680f86934c8a8a4c177e656ed84233b7d87a02ad`, a Pentium III guest with the emulator entropy extension enabled and a fresh disk overlay, EEPROM and explicit settings per boot. The source disk and installed dashboard were left untouched. Command and file-transfer ports were restricted to loopback. The harness verified the active disk and RAM via QMP and uploaded file contents by readback. It polled playback state at test boundaries and progress points, which perturbs timing. The earlier broad **control64** boot completed all seven checks and returned its logs, but the launcher timed out waiting 20 seconds for xemu to exit after QMP quit. The process subsequently exited. Later boots waited longer, used a portable, isolated shader cache, and did not reuse its disk.

1. Start with the uSmooth stage in `xbox/xodk/tests/playback`. Use the clean queue, pace, reserve and coverage patches in that order. Follow the lifecycle recipe for the copy renderer, without the direct-surface ring. Use the same staged HTTP headers at every consumer. The [source hashes](source.json) identify `xbmc/cores/XboxMP4.cpp` after LF normalization.
2. Apply the existing `limited/kit/sd-memory.patch`, `video-stop.patch` and `mm-snapshot.patch` from that lab. Use SD menus. This keeps the earlier double buffer, disabled depth and stencil, 512 KiB vertex staging and video Stop ordering constant. The tested diagnostic used XODK 0.1.16 Beta, FFmpeg n9.1 and the lifecycle trace. A control relink matched the donor's PE code, read-only data, writable data, exception tables and TLS section hashes. The build identifier changed.
3. In the scratch stage run the following with KIT set to the absolute path of this directory. Stop after the first patch for the instrumented control. The combined patch gives the 167 ms trial. The longer patch adds the 333 ms queue and narrows the guard. The checksum trial additionally applies `checksum.patch` and defines `VERIFY_64_PIXELS` only for XboxMP4.cpp. For ablations, apply only `pages-only.patch` or only `packets-only.patch` after the control. The pages-only variant omits the empty counter to match the earlier test.

```sh
python -c 'from pathlib import Path; p=Path("xbmc/cores/XboxMP4.cpp"); p.write_bytes(p.read_text(encoding="utf-8").encode("utf-8"))'
cp "$KIT"/PageFrames.inc "$KIT"/PacketLead*.inc xbmc/cores/
git apply --whitespace=error "$KIT/control.patch"
git apply --whitespace=error "$KIT/combined.patch"
git apply --whitespace=error "$KIT/longer.patch"
```

4. Compile the affected files and relink an independent diagnostic. Record the exact XBE hash. Use a fresh ephemeral disk, copied EEPROM, per-run settings and a local-only controller in xemu. Verify the actual RAM setting, image pages and display dimensions in the guest. Verify fixture hashes on disk. For the matched sweep open **wide, midh, widep, base** in order. In each, wait for media progress, pause, verify the position holds, resume, seek to 45%, verify the first drawn PTS against 9,000 ms, Stop and wait for idle Home. Next play **wide, base, midh, widep** through natural EOF on the same boot. Confirm Home navigation and recover the lifecycle log before exiting the guest. Compare only matched source hashes and output modes.
5. Check every seek and renderer upload, one worker return, balanced GPU release, audio destruction, bookmark and codec close per open, no decoder error, no late or overflow discards, and equal pool allocations and releases. At EOF require the expected number of decoded and handed-off pictures and a successful natural-end callback. Manual Stop and seek can leave queued pictures unshown. A handoff does not establish unique HDMI scanout.

The first command normalizes the disposable MP4 source to LF after the lifecycle marker generator. The Windows generator can produce CRLF, which fails to match the first patch. The complete chain was reapplied to fresh copies of the overlays and reproduced all five source hashes from lifecycle through checksum. [audit.py](audit.py) validates one recovered diagnostic log. Check the guest file hashes, pause response and idle Home state separately.

```sh
python "$KIT/audit.py" life.log wide-stop midh-stop widep-stop base-stop \
    wide-eof base-eof midh-eof widep-eof --no-empty
```

### Synthetic source and host check

[fixtures.py](fixtures.py) extends the lab's FFmpeg test chart with frame markers and moving crops. Generate samples in a new directory. [fixtures.csv](fixtures.csv) records source hashes and Adler-32 over the visible decoded Y, U and V bytes using FFmpeg 9.0.2. The generator reports different bitstreams when encoder versions or settings differ. Repeat both sides of a comparison with exactly the same files. The fastdecode *encoder* tune changes source complexity. The player still decodes the coded stream normally.

```sh
python "$KIT/fixtures.py" "$MEDIA" wide midh widep base high s480 long resume base60
```

The [host check](host.cpp) uses actual FFmpeg packet and buffer APIs with a mock page allocator. It checks packet wraparound and limits, clearing an unfinished queue, a denied allocation, the 128 MiB bypass, writes beyond the page boundary and holding the last AVFrame past codec destruction. The release callback must wait for that final reference. For the tested MinGW setup FFHOST points to a configured static FFmpeg n9.1 source build with H.264, its parser, MOV and file access, without assembly or threading. Adapt system libraries for a different host. Keep assertions enabled.

```sh
g++ -std=c++17 -O2 -DTEST_LEAD2 -I"$FFHOST" "$KIT/host.cpp" \
    "$FFHOST/libavformat/libavformat.a" "$FFHOST/libavcodec/libavcodec.a" \
    "$FFHOST/libavutil/libavutil.a" -lm -latomic -lole32 -luser32 -lbcrypt -o check
./check "$MEDIA/wide.mp4" bc73246b "$MEDIA/midh.mp4" a30cad72 \
    "$MEDIA/b3020.mp4" ad4d8cd9 "$MEDIA/h2420.mp4" 0286f653 \
    "$MEDIA/small480.mp4" d2b8d4a5 "$MEDIA/long.mp4" d678d0f9
```

All [six host checks](host-results.json) matched over 4,824 frames. A matching 32-bit rolling checksum is a regression signal. It cannot prove the absence of all byte differences or check GPU sampling, display, audio or speed.

The experiment code is GPL-2.0-or-later. Credit to Kodi, FFmpeg's libavcodec and libavutil maintainers for the decoder and buffer APIs, and the XODK and xemu projects for the runtime and isolated test environment. The chart follows the existing Omega playback lab. No SDK, FFmpeg binary, console image or media file is included.
