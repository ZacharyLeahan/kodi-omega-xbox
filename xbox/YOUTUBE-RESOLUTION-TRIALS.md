# Native YouTube resolution trials

See the [physical Xbox video benchmarks](VIDEO-CEILING.md) for the 128 MiB playback trials, encoding guidance and limits of the experimental builds.

This is a historical record of the opt-in experiments on the direct YouTube client from [PR 112](https://github.com/ZacharyLeahan/kodi-omega-xbox/pull/112). The ordinary Watch and MCP paths retain the 240p selection. The experimental selectors required the separate research checkout, tracing and hardware test or xemu options. The integrated Release omits them.

## NV2A and H.264 on the original Xbox

On December 31, 2026 the same 128 MiB console ran the [Computerphile clip](https://www.youtube.com/watch?v=IAkj32VPcUE) over direct HTTPS at 1280x720, 25 fps with AAC. Output was 720p. These are regular kernel runs with XODK 0.1.16-BETA, the serialized range reader and the Pentium III FFmpeg patch. The OXOS profile below informed the experiment. The measurements here come from the player on the physical Xbox.

**Full 720p25 requires one new picture every 40 ms and continuous audio.** Even bypassing all planar draws after the first one, the player decoded only 675 pictures in 34.724 s (19.44 fps, 51.4 ms each). Audio, demux, network, GUI and synchronization still ran. This control bounds what eliminating uploads alone could achieve in this workload. It does not measure an isolated decoder. The bypass build counted consumed pictures as presentations internally, so its presentation fields are blank in the [run data and XBE hashes](tools/youtube-nv2a-hardware.csv).

| Build | Wall s | Decoded | Shown | Shown fps | Media speed | Audio underruns |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Existing planar uploads | 39.838 | 682 | 677 | 16.99 | 0.684x | 466 |
| Bypass after first draw | 34.724 | 675 | - | - | 0.777x | 341 |
| Direct planes, full GPU wait | 44.932 | 707 | 702 | 15.62 | 0.629x | 558 |
| Direct planes, padded rows, texture fences and x86 CABAC | 44.711 | 781 | 771 | 17.24 | 0.698x | 501 |
| Normal uploads, x86 CABAC and revised quarter-pixel prediction | 39.823 | 668 | 661 | 16.60 | 0.671x | 473 |
| Both revised decoder and padded direct planes | 39.815 | 699 | 692 | 17.38 | 0.702x | 458 |
| Combined, adaptive | 64.004 | 1,035 | 984 | 15.37 | 0.9998x | 0 |

The first six runs used fast mode, which disables in-loop deblocking without requesting skipped frames. The adaptive run also discards non-reference frames when audio runs low. Results use the final pre-seek checkpoint, CPU uses changes in elapsed and idle counters after the first checkpoint, and free memory is the minimum MCP sample. The source starts at the same point in each trial. Clip complexity, network conditions and checkpoint lengths vary. These single runs cannot resolve small gains. The adaptive player drew the requested 95.000-second picture and advanced to 102.289 seconds in MCP. It logged no underruns through the last post-seek checkpoint.

### Reading decoder planes directly

[Omega's renderer](port/xbmc/cores/XboxPlanarVideo.h) already gives NV2A three 8-bit textures to filter, scale and convert to RGB. The experiment used FFmpeg's get_buffer2 with pooled, cached, contiguous 4:2:0 frames in GPU-addressable memory. A private XODK binding based on the XODK contributors' back_buffer_texture.cpp exposed the planes as borrowed linear L8 textures. It retained the AVFrame through GPU use and wrote back the CPU cache before sampling. The first version used tight rows and glFinish. The second used 1408/704-byte strides and waited on each texture's previous use. It also enabled FFmpeg's x86 CABAC path, so the difference between those runs cannot be attributed to fences alone.

Counters confirmed 771 direct presentations with zero fallback uploads in the padded trial and 692 with zero fallbacks in the combined fast trial. Windows companion Cam Link recordings confirmed visible motion. Their 60 Hz capture frames include repeats. The combined decoder trial avoided temporary vertical source copies and used MMX rounded averages. The 8-bit quarter-pixel routines matched FFmpeg's C reference in 24,576 host block comparisons across sizes, offsets, put and average. That test covers the interpolation changes only.

These builds remain experiments. A private GL binding, contiguous memory pressure and cache synchronization are substantial costs for a small observed difference. No new runtime default or SDK dependency follows from this trial.

### Can NV2A do chroma motion compensation?

The [isolated hardware probe](xodk/tests/h264/README.md) ran the H.264 4:2:0 interpolation calculation offscreen using GL_LINEAR on an 80x80 L8 texture. It compared all 64 eighth-pixel phases against the integer formula. The Xbox produced the same mismatch counts in two separate launches, with no GL error and all whole-pixel controls correct.

| Input | Wrong samples out of 4,096 | Maximum absolute error |
| --- | ---: | ---: |
| Decoded U plane crop | 304 | 1 |
| Pseudorandom | 930 | 2 |
| Checkerboard | 488 | 1 |

In a larger checkerboard trial, 7,200 8x8 blocks covered 460,800 samples, the size of both 720p chroma planes. Over four passes, immediate-mode submission through glFinish took **49.46 to 49.84 ms**. Synchronous BGRA readback added **520.23 to 520.33 ms**. The existing MMX routine took **2.55 to 2.56 ms** reusing a hot 80x80 working set. The GPU wrote a full framebuffer and disagreed on 55,480 samples each pass. Timings include scheduling during playback. They characterize this GL path, not the hardware's peak throughput. See the [raw counters](xodk/tests/h264/results.txt).

This sampler path would change reference pixels and can propagate errors into later pictures. Even free readback would leave the measured submission and completion time above the entire 40 ms budget. FFmpeg also needs those pixels for residual reconstruction and later predictions. Keep motion prediction on the CPU. A future GPU experiment should first demonstrate exact arithmetic and avoid reading individual predicted blocks back through GL. This test did not implement GPU luma six-tap filtering, entropy decoding or transforms.

The small probe XBE was `8f88b7713b9f2d7d4e01a6234adea2f2de92435cecf3666875a03c944f37459a`. The expanded batch XBE was `2f3e5596c6a90173464241107d9b7d74b34af6b5b0d9f3ceb94ff1a7fb7516d5`. The restored ordinary build passed the link and kernel import checks as `f6df1f295a7906ab37ead282faae59cd868ebf282a42d1fb91f6425caf9818ec`.

## Network retest on hardware

On December 31, 2026, a 128 MiB original Xbox streamed both resolutions on its normal kernel. The [player change](xodk/application/addons/YouTubeStream.cpp) keeps separate audio and video prefetch queues, with one HTTPS range transfer at a time per playback. A temporary download worker requests above-normal priority so it can drain its socket while video decoding keeps the CPU busy. Both changes were tested together. The installed XODK SDK and its 64-buffer network configuration are unchanged.

### What caused the stalls?

Two readers can occupy more zero-copy receive buffers than the XODK interface provides. While CPU-bound work delays the readers, even unrelated packets compete for that pool. The [standalone test](xodk/tests/network/README.md) reproduced receive starvation without Kodi, FFmpeg or the renderer. During the initial hardware trial it completed 48 paired requests in 13.226 seconds with the CPU otherwise idle. With two busy workers it completed 16 in 72.507 seconds and logged 364 no-buffer events. It recovered after load stopped.

The original Omega download pattern also exhausted all 64 buffers. In a 720p trial it logged 178 no-buffer events, no link changes and three audio underruns. Increasing the ring to 128 improved the result, but it still reached zero free buffers. With the application change, the 64-buffer trials below kept at least three buffers free at every sample and had no no-buffer interrupts. The first hard disconnects predated the counters. This reproduces a mechanism for stalls, without proving every previous loss of LAN connectivity had the same cause. See the [upstream proposal](XODK-UPSTREAM-CANDIDATES.md#receive-buffers-under-load).

### Matched playback trials

All trials used XODK 0.1.16-BETA, the optimized FFmpeg objects, 720p display output and the opt-in resolution build. The 25 fps source was [Inside the CPU](https://www.youtube.com/watch?v=IAkj32VPcUE). The 30 fps source was [The Most Complex Borders in Europe](https://www.youtube.com/watch?v=oE93J33SfHY). All used direct HTTPS. No proxy or transcoding was involved.

| Request scheduling | Buffers | Input and decoder | Wall s | Shown fps | Media speed | CPU | No-buffer events | Audio underruns |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Concurrent | 64 | 720p25 adaptive | 59.13 | 13.68 | 0.938× | 93.6% | 178 | 3 |
| Concurrent | 128 | 720p25 adaptive | 69.19 | 14.61 | 1.000× | 99.6% | 36 | 0 |
| Concurrent | 128 | 480p25 fast | 64.68 | 24.97 | 1.000× | 78.7% | 0 | 0 |
| Concurrent | 128 | 480p30 fast | 49.51 | 25.29 | 0.860× | 99.4% | 0 | 368 |
| Serialized, priority readers | 64 | 720p25 adaptive | 79.37 | 14.63 | 1.000× | 99.6% | 0 | 0 |
| Serialized, priority readers | 64 | 480p25 fast | 64.81 | 24.98 | 1.000× | 78.5% | 0 | 0 |
| Serialized, priority readers | 64 | 480p30 adaptive | 49.68 | 23.37 | 1.000× | 98.1% | 0 | 2 |

Both serialized 25 fps trials drew the requested 95.000 s frame. MCP subsequently reported 101.351 s at 720p and 104.549 s at 480p. Silent Cam Link recordings via the Windows companion showed moving video at each resolution. Each 12.02 s file decoded to 721 output frames, including repeated pictures. The player counts unique presentations. Adaptive playback skips non-reference pictures to protect audio, so matching the media clock does not establish full-frame playback.

### Confirmation with the unmodified SDK driver

The final XBE used the same optimized decoder and trace options, linked directly against the packaged XODK network driver. There was no NIC instrumentation or ring override. Both requests streamed throughout the test. The player and local control stayed reachable. The 720p trial drew 185.000 seconds after seeking and continued past 195 seconds. The 480p trial drew 95.000 seconds and passed 104 seconds.

| Input | Shown / wall s | Shown fps | Media speed | CPU | Late | Audio underruns | Minimum free MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 480p25 fast | 1617 / 64.750 | 24.97 | 0.9998× | 77.7% | 0 | 0 | 45.65 |
| 720p25 adaptive | 1901 / 124.754 | 15.24 | 0.9997× | 99.8% | 79 | 1 | 30.07 |

The change is in Omega's normal YouTube streaming path. Explicit height and decoder controls are still experimental. The ordinary build also passed the kernel import and packaging checks. These runs validate the selected clips and intervals, with no claim about a whole movie, every network or every video.

The [run data](tools/youtube-network-hardware.csv) uses the last player checkpoint before a seek. CPU uses elapsed and idle differences between the first and last pre-seek checkpoints. The driver counters span playback through stop, including any seek and nearby control traffic. The diagnostic driver sampled ownership every 500 ms and counted receive-no-buffer interrupts. An interrupt can represent multiple packets. Rows with the unmodified driver have blank diagnostic fields. The reported memory minimum is the lowest MCP sample. Live delivery conditions vary between runs.

### Network test executable identities

| Runs | XBE SHA-256 |
| --- | --- |
| Standalone idle | `b2da8c160b307cf372459a42b939cd16b7b426446e0cbf5fb8832f8d00c87c6f` |
| Standalone loaded | `791a3930e9d6116123750e2847282fa29e4ba306e78d2a446f20fe3c823b7283` |
| watchHD | `1d647ced6e2a40f946349d282db315998e496dc97113cf7ed459f9d72d617af9` |
| ringHD, ringSD, ring30 | `360c22d4247a69be6d67922e36d93f0bcfd37163f203a9cd0cf62e70f5ded861` |
| serialHD, serialSD, serial30 | `0298ff927c3fce4c39936920d521984cad55b6ec0e12ff23c5baded9f2db7a33` |
| cleanHD, cleanSD | `6b06835413b5e80dd8146f89cece2b9d38e7ef6783b8256e9a0c35feb1a3e59c` |

## Earlier 720p trials on the original Xbox

On December 31, 2026 we streamed [Inside the CPU](https://www.youtube.com/watch?v=IAkj32VPcUE) directly from YouTube on a physical 128 MiB Xbox. The source was 1280×720 H.264 at 25 fps with AAC. The display also ran at 720p. The console clock had been corrected before this series. There was no proxy, transcoding, emulated entropy or process clock override.

**720p remains experimental.** On the regular kernel, adaptive playback presented 541 pictures over the first 33.957 seconds (15.93 fps), advanced 33.955 seconds of media and recorded zero audio underruns. It then stalled. Counting that stall, the last checkpoint reached only 34.922 seconds in 44.754 seconds (12.29 fps, 0.780×). A second attempt reached the same media timestamp in 47.410 seconds. A silent Windows companion Cam Link recording confirmed motion in the opening 15 seconds. Its 901 capture frames include repeats.

Under OXOS the adaptive decoder with the new pixel routines presented 846 pictures in 59.505 seconds (14.22 fps), advanced 58.949 seconds (0.991×) and logged 13 audio underruns at 99.9% CPU. No single run demonstrated sustained playback of all 25 source pictures per second. Keeping every picture would need roughly 66% more throughput than the best no-skip profile below.

On later attempts the Xbox stopped responding on the LAN. Cam Link and direct S3 input still worked. Stream logs recovered after exiting showed failed range reads even with no periodic MCP polling. The seek to 95 seconds could not be verified. Raising the video range limit from 192 to 768 KiB also failed and was reverted. The evidence does not identify an SDK fault. The later network retest above isolated receive pressure with a standalone range reader.

A second clip, [The Most Complex Borders in Europe](https://www.youtube.com/watch?v=oE93J33SfHY), opened at 854×480 and 30 fps in fast mode. It presented 126 pictures over 4.348 seconds before a range failure. That is too short to establish 30 fps playback. The best sustained 480p result below is from the previous MMX build.

### Where the cycles went

XODK 0.1.16-BETA with the OXOS 0.6.11-BETA boot XBE sampled at 500 Hz using matching symbols. In 4,419 samples from the earlier MMX build, luma prediction accounted for 11.8% of self time, chroma 10.6%, memcpy 9.3%, CABAC macroblock decoding 6.7% and diagonal luma 4.5%. Compare the same opening with `decode: fast` on that kernel, without intentional frame skipping.

| Trial | Presentations / wall s | FPS | Media speed | Decision |
| --- | ---: | ---: | ---: | --- |
| Previous MMX | 281 / 19.436 | 14.46 | 0.583× | Baseline |
| XODK linear texture streaming stores | 282 / 19.506 | 14.46 | 0.581× | Discarded |
| SSE1 row copies and chroma fast paths | 294 / 19.495 | 15.08 | 0.607× | Retained |
| Also reuse five vertical luma rows in MMX registers | 271 / 19.479 | 13.91 | 0.561× | Discarded |

The retained [FFmpeg patch](xodk/player/pentium3-h264.patch) uses unaligned 8- and 16-byte copies for whole pixels and intermediate blocks. Chroma now copies integral positions directly and uses rounded byte averages for single-axis half steps. These are bit-exact optimizations. Deblocking and picture skipping are separate playback choices. The [host regression](xodk/player/test-h264-mmx.c) passed 12,369,920 pixel comparisons with buffer guards. A separate comparison of the complete FFmpeg n9.1 quarter-pixel dispatch tables against the original C code matched 96,000 put and average blocks at 4, 8 and 16 pixels across all 16 offsets.

### Reading the measurements

The [run data](tools/youtube-720p-deep.csv) uses the final pre-seek player checkpoint, excluding startup buffering. FPS is presentations divided by wall time. Speed is media time divided by wall time. CPU uses XODK elapsed and idle differences from the first checkpoint to the last. The play acknowledgement precedes the first picture. Free memory is the lowest MCP sample. Blank memory cells mean no successful host sample. CPU needs two checkpoints. The three runs with less than five seconds of counters are incomplete runs. Underruns count transitions to an empty audio queue. A blocked read can halt the player loop without incrementing that counter. Camera frames include repeated presentations.

For the adaptive trial set `{"action":"play","video_id":"IAkj32VPcUE","height":720,"decode":"adaptive"}` on the test build. It starts with the fast decoder and checks queued audio after each video packet read. Below 75% of the startup reserve it asks FFmpeg to omit non-reference pictures. It resumes normal picture selection when the queue recovers. Startup and seeking keep reference reconstruction intact. On the upgraded console the final 720p build budgets at most half the available memory for up to 24 pictures and caps the audio queue target at 800 ms. Earlier adaptive runs with a 500 ms ceiling had seven and thirteen underruns on OXOS. Different kernels and run lengths prevent attributing all differences to buffering.

The streaming code reserves each bounded segment once. The experimental build retries one closed, timed-out or failed transport connection. It still verifies certificates, HTTP status, range and length.

### Build identity

The experiment compiled three FFmpeg n9.1 objects and linked them ahead of the existing archive. Rebuild FFmpeg with the patch to reproduce from source. The [XODK tracker](XODK-UPSTREAM-CANDIDATES.md#profile-reports-with-one-memory-snapshot) records a separate profiling tool bug. No rendering SDK changes are required.

| Run in CSV | XBE SHA-256 |
| --- | --- |
| orig | `58816a6a04b6f9c69b2becf83270d155fb94d1f509a383c6b6f29fab232adc09` |
| texB | `8efbe8c1a22cde633a90728d0aa6d25fb4fd25247ea0cdf99f540d6eed267a89` |
| adaptOx | `22181709dbedb085d21a1a59779292f2da5953d6488922a4471a98d7bae0c0ec` |
| codec, codecOx | `773af2b417a355b1e2097792fb0ab80a6330e7d1d78e659587494880df324788` |
| slide | `c5fae7c35d502ea4b47c33d43213394aecf9019dc419c9a166acd63de1f7e06a` |
| retailAdaptive, retailB and other regular kernel trials except rangeHD | `fe9abd7a7dd2f8ace883668f9da58ff4652b33dfe37407d15fde67c829a8f601` |
| rangeHD, discarded larger requests | `0cf3deb177f2d0c8e9bc3b73867aa5072e12c6dcfb04c95160028902a26d2d5b` |

## 480p with MMX prediction

On December 31, 2026, the 128 MiB Xbox sustained **24.97 of 25 fps** with direct YouTube playback at 854x480 and 720p output. This was the same [Inside the CPU](https://www.youtube.com/watch?v=IAkj32VPcUE) clip used below. The fast setting disables the H.264 loop filter and permits fast decoding. It can show block edges. Neither setting below requested frame skipping. The normal Watch selection is unchanged.

| Kernel and build | Decoder | Wall seconds | Presented fps | Media speed | CPU busy | Late | Audio underruns |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| OXOS, original | fast | 19.186 | 19.18 | 0.784x | 100% | 8 | 169 |
| OXOS, MMX prediction | fast | 19.531 | 24.73 | 1.000x | 91.9% | 2 | 0 |
| OXOS, plus chroma row reuse | fast | 19.505 | 24.81 | 0.999x | 88.7% | 0 | 0 |
| Regular kernel, final | fast | 64.670 | **24.97** | **1.000x** | 81.5% | 1 | 0 |
| Regular kernel, final | normal | 65.056 | 23.35 | 0.937x | 98.1% | 5 | 220 |

The final fast run presented 1,615 frames in 64.670 seconds, with 64.648 seconds of media progress. MCP acknowledged playback in 0.994 seconds and sampled at least 45.84 MiB free. A 15-second silent Windows companion Cam Link recording on the regular kernel confirmed moving pictures. Audio counts come from Omega. OXOS's Cam Link output was black, so its rows are instrumented playback results only.

### What the profiler changed

The installed OXOS 0.6.11-BETA boot XBE and XODK 0.1.16-BETA provided 500 Hz CPU captures with each build's unstripped symbols. Use the debugger IP shown by XODK, which can differ from the title IP.

    xodk profile capture CONSOLE_DEBUGGER_IP --for cpu --samples 500 --seconds 9 --symbols xbox/build/omega-xodk/xbmc --out youtube.xprof
    xodk profile report youtube.xprof

The baseline's 4,441 samples put 12.8%, 10.8% and 8.4% of self time in horizontal, vertical and diagonal quarter-pixel luma filters and 9.8% in chroma interpolation. The [FFmpeg patch](xodk/player/pentium3-h264.patch) uses Pentium III MMX for those 8-bit paths and weighted prediction. Keeping each horizontally filtered chroma row for its second use reduced chroma self time from 12.2% to 7.7% across the two optimized captures. XODK's automatic GPU verdict uses the 60 Hz display loop. The table measures distinct player presentations and the media clock against the 25 fps source.

The experiment incrementally rebuilt three FFmpeg n9.1 objects, linked them ahead of the existing archive and verified the patched files against the build recipe. For a fresh build follow the [XODK recipe](README.md#xodk-application), rebuilding FFmpeg first. At that revision the x86 regression compared 12,144,640 output pixels and buffer guards against scalar formulas. The one-off clock utility was separate. The corrected Xbox system time survived the OXOS session and a full reboot. No clock override was linked into any of these five runs.

These are single-clip results. The Xbox also lost network connectivity on other attempts, including an interrupted normal run before the successful retry. No seek or 30 fps acceptance is implied. Speed here is checkpoint media milliseconds divided by wall milliseconds. CPU uses the first to last checkpoint. The [measurement CSV](tools/youtube-480p-mmx.csv) includes the build hashes.

## Earlier physical baseline, December 31, 2026

Before the MMX patch, 360p was the highest full-speed source tested on this Xbox. The one-minute run presented 1,499 pictures in 60.026 seconds with one late picture and zero audio underruns. The source was [Inside the CPU](https://www.youtube.com/watch?v=IAkj32VPcUE), 25 fps, streamed directly from YouTube using H.264 and AAC. The same clip and decoder on xemu sustained 480p. More titles and longer tests are needed before changing the 240p default.

| Source | Decode | Display | Xbox fps | Speed | CPU busy | Min free MiB | Underruns / checkpoint seconds |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 720p | normal | 720x480 | 8.5 | 0.34x | unmeasured | 35.2 | 99 / 12.60 |
| 720p | fast | 720x480 | 10.2 | 0.42x | unmeasured | 50.5 | 198 / 19.32 |
| 720p | skip_nonref | 720x480 | 9.2 | 1.00x | unmeasured | 53.5 | 11 / 24.78 |
| 720p | normal | 1280x720 | 8.5 | 0.33x | 99.9% | 31.9 | 144 / 17.95 |
| 480p | normal | 1280x720 | 17.8 | 0.74x | 100.0% | 48.4 | 238 / 19.74 |
| 480p | fast | 1280x720 | 21.5 | 0.86x | 99.9% | 47.8 | 125 / 19.24 |
| 360p | normal | 1280x720 | 25.0 | 1.00x | 83.9% | 54.4 | 0 / 60.03 |

With SD output, xemu presented 17.3 fps in normal mode and 19.4 fps in fast mode at 720p. On the console, changing only the display target between the normal trials made little difference to throughput. The CPU was nearly saturated during HD playback. Skipping non-reference frames made the media clock look much better than the picture cadence.

[Hardware CSV](tools/youtube-resolution-hardware.csv) includes a shorter 360p run. FPS uses the final pre-seek Omega checkpoint. CPU uses XODK elapsed and idle deltas between the first and last pre-seek checkpoints in the HD build. Speed uses the fourth through last MCP polls. Sampling pauses were 0.67 s on SD and 1.28 s on HD. The timestamp for MCP play acknowledgement precedes the first picture. The Windows companion provided direct S3 P1 input and silent Cam Link recordings. Audio evidence comes from the player counters.

The 720p seek stalled at 65 seconds. At 360p the player drew 95.000 seconds and reached 96.662 seconds before a range read failed. MCP missed that advance. Both the 720p skip trial and an interrupted SD 480p attempt also had range failures without a seek. The latter had only one host sample and is excluded. Network reliability is still open.

### Repeating the hardware test

Use XODK v0.1.16-BETA with a correct console clock, an isolated writable application directory and an authenticated local MCP profile. Build with `-DKODI_YOUTUBE_HARDWARE_TEST=ON -DKODI_YOUTUBE_TRACE=ON -DKODI_XEMU_RDRAND=OFF`. Select `-DKODI_XBOX_HD_MENUS=ON` for 720p output or OFF for SD. Use the MCP steps below starting at step 2. Do not deploy the xemu binary to a console.

The console reported June 12 while the live certificate observed on the host began November 30. Search and playback failed initially. The measured XBEs used a temporary process-local C clock initialized with PC UTC at build plus monotonic elapsed time. Certificate verification stayed enabled. This was a session-specific test aid and is unsuitable for distribution. The system clock was unchanged.

- SD test XBE SHA-256 `7aea21890f352a9e9ca45ea2429147f7f075c20081fe89cee3caf0e3287402d4`
- HD test XBE SHA-256 `b3f5435e5611f72c06bf4b40dc4aaa2b6cbb1c1f9c1b25a4a131305253a9dcb0`

## Reproduce on xemu

These steps require the original instrumented experiment and its paired dependencies. The current source does not include those RPC selectors. Never use the emulator entropy option on hardware.

1. Build with `bash xbox/xodk/application/build.sh --xemu-rdrand -DKODI_YOUTUBE_TRACE=ON`. Use the [xemu HTTPS setup](xodk/tests/https/README.md) and a disposable 128 MiB guest with writable application storage. Never deploy this XBE to hardware.
2. On the authenticated MCP endpoint, confirm the `youtube` tool advertises `height` and `decode`. Start idle and pass the following arguments to the tool.

```json
{"action":"play","video_id":"IAkj32VPcUE","height":480,"decode":"normal"}
```

3. Verify reported width, height and fps, then verify moving pictures and an advancing `media.now_playing` position. Test 240, 360, 480, 720 or 1080. An unavailable height fails instead of silently choosing a different stream. The player uses the H.264 dimensions supplied by YouTube and verifies the picture size as it decodes. The same itag can carry a lower-resolution original.
4. For a seek use `{"action":"seek","video_id":"IAkj32VPcUE","seconds":95}`. Check for continued progress after landing, then stop with `{"action":"stop","video_id":"IAkj32VPcUE"}`. Preserve `Q:\yt-res.log` and `Q:\yt-stream.log`. The former records cumulative counters every five seconds. Its wall clock resets at seek and excludes startup buffering. Use the last checkpoint before seeking. The latter logs the first picture timestamp, media bytes and range failures.
5. Repeat with the same clip and settings. `normal` keeps the standard decoder. `fast` disables the H.264 in-loop deblocking filter and enables fast decoding, which can reduce quality. It uses a larger audio cushion for 480p on an upgraded guest and limits the HD picture queue. `skip_nonref` also omits non-reference pictures in the decoder. `adaptive` only requests this when audio runs low. Check actual presented fps even if the media clock is on time. Skipped frames never reach the late-frame counter.

The emulator experiment allows 1920x1080 YouTube input and raises the encoded 1080p segment limit from 2 to 3 MiB. Four segments on the Computerphile track exceeded 2 MiB. The increase stays specific to the 1080p format. No account, server, transcoding or predownload is needed.

## xemu test conditions

XODK v0.1.16-BETA, 128 MiB xemu, standard-definition display. Resolution refers to the source being decoded. [Inside the CPU](https://www.youtube.com/watch?v=IAkj32VPcUE) supplies 25 fps across all heights. [The Most Complex Borders in Europe](https://www.youtube.com/watch?v=oE93J33SfHY) supplies a second workload at 30 fps. These are short, single-run observations. Guest CPU busy estimates use idle and tick deltas. Free memory is the lowest sampled during playback before seeking. Network and content complexity vary. Frame and audio counters are from Omega, independent of host capture cadence.

## xemu results

| Input | Mode | Presented fps | Media speed | Guest busy | Min free MiB | Audio underruns |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 426x240, 25 fps | normal | 25.0 | 1.00x | 33% | 64.2 | 0 |
| 640x360, 25 fps | normal | 25.0 | 1.00x | 49% | 60.9 | 0 |
| 854x480, 25 fps | normal | 24.9 | 1.00x | 74% | 57.4 | 0 |
| 854x480, 30 fps | normal | 28.4 | 0.96x | 94% | 54.2 | 50 |
| 854x480, 30 fps | fast | 29.2 | 1.00x | 90% | 47.5 | 10 |
| 1280x720, 25 fps | normal | 17.3 | 0.69x | 100% | 36.7 | 141 |
| 1280x720, 25 fps | fast | 19.4 | 0.77x | 100% | 48.7 | 138 |
| 1280x720, 25 fps | skip_nonref | 9.6 | 1.00x | 51% | 54.3 | 0 |
| 1920x1080, 25 fps | fast | 7.5 | 0.31x | 100% | 28.3 | 105 |
| 1920x1080, 25 fps | skip_nonref | 8.8 | 0.97x | 95% | 35.2 | 8 |

The 25 fps 480p run presented 1,497 frames over 60.052 seconds with two late pictures and no audio starvation. It drew the requested 95.000 second frame after seeking and advanced beyond 103 seconds. The first attempt to open 480p failed before playback. A retry and the longer run succeeded. The 30 fps run used a different clip and had underruns even after widening the audio buffer. Workload varies with motion, bitrate and network timing. The 720p and 1080p trials sacrificed either speed or most of the source frames. See the physical Xbox trials above for the same 25 fps clip.

The [per-run CSV](tools/youtube-resolution-xemu.csv) separates MCP play acknowledgement from visible playback and records the last pre-seek checkpoint. CPU and speed use host samples from the fourth poll to the last pre-seek poll. Seek time is the first poll more than 50 ms past the target. Counts span different test lengths. The optional 1080p path requires the enlarged segment allowance. The original 2 MiB parser refused that stream.

### XBE SHA-256

- Initial tests (cpA, cpB, border), 2 MiB segment limit, normal decoder, 65 second seek. `4e1e4893746db42ee56d62e176e1f0b75d0654e7f6b6e39a229bbffa2d40c061`
- Fast trials (fast, speed), 3 MiB limit on 1080p, 65 second seek. `764a2f798ded3f842f6dfc05310b92439e70709393a1d171b6b825ac97dc86ec`
- Final selectable modes (skip, tune, long), 95 second seek. `33f30b547758b225165edb4541d10f378aca0c999da74d67a5e55fd5b9d85576`
- Ordinary build with tracing and emulated entropy off, link and kernel checks only. `ae763c8605eb46f45f252169fb437ade6e7c0d8475bc30212e4ed313d2948028`
