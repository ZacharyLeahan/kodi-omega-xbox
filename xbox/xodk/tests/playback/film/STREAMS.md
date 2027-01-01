# 720p decoder experiments on Xbox

> Historical experimental inputs. Use the [open movie policy](../../../../OPEN-MOVIES.md) for new benchmarks and demos.

Use the [ceiling report](../../../../VIDEO-CEILING.md) for interpretation. The sample application requests native H.264 YouTube streams with stereo sound. Y72025 is Computerphile, Inside the CPU (IAkj32VPcUE). Y72024 is Big Buck Bunny (YE7VzlLtp-4). Each starts at the beginning. The fast setting enables FFmpeg FAST and skips in-loop deblocking. It changes quality and does not request skipping any frames. The scope is limited to the tested sources.

## Evidence

[Stream measurements](streams.csv) include each XBE hash, the final periodic sample before stopping, CPU and memory. [Periodic samples](reports.csv) preserve the underlying data. Queries at the start and end check player progress. The samples are about five seconds apart. The last sample can vary from run to run, and the first 25 seconds are easier than the next section. The first 600-draw rate below uses [linear interpolation between the surrounding checkpoints](through-600.csv). This estimates equal work more closely without asserting exact source-frame identity. It covers around 24 seconds of the 25 fps source and 25 seconds of the 24 fps one. Video-only throughput divides decoded frames by time spent inside packet decode, including preemption. A separate discard-only test omits all rendering and audio decode.

| Build | Target | First 600 fps (est.) | Final checkpoint fps | Media / wall | Audio empty | CPU % | Low free MiB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fFilm | 720p25 | 21.101 | 20.293 | 0.81178 | 357 | 99.4 | 43.53 |
| fFilm | 720p24 | 19.349 | 18.762 | 0.78218 | 249 | 97.86 | 41.36 |
| fSeven | 720p25 | 21.36 | 20.526 | 0.82111 | 346 | 99.36 | 45.18 |
| fWeight | 720p25 | 22.059 | 21.024 | 0.84152 | 315 | 99.29 | 45.11 |
| fBoth | 720p25 | 22.257 | 21.312 | 0.85272 | 294 | 99.23 | 45.25 |
| fCache | 720p25 | 22.532 | 21.624 | 0.86515 | 272 | 99.19 | 45.12 |
| fCache | 720p24 | 21.052 | 19.459 | 0.81134 | 285 | 97.36 | 42.38 |
| fColorLayout1344 | 720p25 | 22.885 | 21.914 | 0.87561 | 250 | 99.07 | 43.77 |
| fDirect1408 | 720p25 | 23.881 | 22.627 | 0.90534 | 194 | 98.53 | 44.19 |
| fFastColorLayout1344 | 720p25 | 22.936 | 21.906 | 0.87646 | 252 | 99.13 | 43.83 |
| fFastColorLayout1344 | 720p24 | 21.143 | 19.561 | 0.81538 | 282 | 97.4 | 43.2 |
| fFastColorLayout1344 | 480p30 | 29.98 | 29.971 | 0.99977 | 0 | 92.55 | 17.47 |
| fFastColorLayout1344 | 720p25 | 22.84 | 20.915 | 0.83682 | 758 | 99.59 | 42.5 |
| fIlp | 720p25 | 22.665 | 21.72 | 0.86905 | 274 | 99.13 | 44.31 |

## How to interpret the trials

All changes were opt-in and linked into private test executables. fFilm is the timed release with measurements. It already contains the historical MMX kernels and earlier prefetch and CABAC work. Normal movie playback still uses its full decoder settings. The 720p YouTube tests deliberately use the fast quality trade-off.

* fSeven enables the seven-register i386 CABAC path in one translation unit. The public entry points retain stack realignment. FFmpeg has separate [32-bit inlining](https://github.com/FFmpeg/FFmpeg/commit/182663a58a7a099e02e76da3b0f96d63e5c26a6d) and [register availability](https://github.com/FFmpeg/FFmpeg/commit/f1dba9e4988e78738ad9065e4639b82b8355774a) constraints. A host test compared 2,097,152 bins and 65,536 residual blocks.
* fWeight substitutes an MMX implementation of weighted prediction, including exact quarter blends. The host harness checked 98,304 blocks and 12,648,448 implicit pixel cases. The +128 edge case matters, as shown by [FFmpeg's correction](https://github.com/FFmpeg/FFmpeg/commit/e1009665759d4a3938dd2dd07b7e84d8bc9c5290). fBoth combines the two changes. fCache adds specialized neighboring-block caches for progressive inter 4:2:0 with generic fallbacks. The supplied Baseline movies use CAVLC and disable weighting. They cannot validate these CABAC improvements.
* fColorLayout1344 adds a pooled surface with 1344/672 byte strides, aligned plane origins separated by 1024 bytes modulo 4096 and successive frame origins separated by 352 bytes modulo 4096. The name refers to cache placement. There is no color processing change. The host FFmpeg test matched all visible YUV bytes of two 480-frame High and Baseline samples with both tested strides. A 16 KiB, four-way, 32-byte-line L1 model suggested that offsetting coincident planes matters more than merely widening the pitch. The model omits timing, instruction fetch, write combining and cache replacement details.
* fFastColorLayout1344 adds a 16x16 full-pixel copy and sliding-window horizontal interpolation. It is close to the preceding run on the console. Its short host speedups do not establish a useful whole-film gain. fStockColorLayout1344 uses the underlying decoder's prefetch in place of the custom schedule.
* fDirect1408 changes both the surface type and stride. The Xbox GPU samples a physically contiguous YUV allocation at pitches 1408 and 704, synchronized with a cache writeback and texture-use fences. The XODK texture experiment adapts its MIT-licensed borrowed-texture design. It issued 900 direct draws and zero CPU plane uploads in this run. It is a diagnostic result only. fColorDirect1408 combined this with changing offsets inside the allocations and froze. A fixed Cam Link picture, no USB input completions and unavailable HTTP and FTP required a physical restart. There is no evidence that this particular failure was a network disconnect. The failed combination is excluded from timings. Keep the direct binding path out of ordinary builds until ownership, retirement and cache visibility have independent hardware stress coverage.
* fCacheCeiling drains packets and decodes video while discarding pictures and audio. It spends no time presenting or feeding audio. The 25 fps source reached 667/25.122 s (26.55 fps), leaving about 2.3 ms per frame in that interval. The 24 fps source reached 696/30.150 s (23.08 fps), including input. The last 88 pictures took 5.019 s. These are workload samples rather than a bound for all H.264 streams. A decoder that merely equals source rate in isolation has no margin for deadlines.

## Profiling and controls

The OXOS 0.6.11-BETA boot used the same XBE and symbols as the regular fFastColorLayout1344 run. At 500 Hz XODK reported 289 display intervals, 47.3 ms average against 40 ms, 184 over budget, with no lost events or truncated stacks. These intervals are profiler observations, distinct from the player draw count. The leading self samples included memcpy 14.3%, xbox_prefetch_mb 5.7%, neighbor cache fill 4.0%, the 2D chroma loop 3.7%, 16-wide full-pixel copy 3.4%, xbox_bi 3.4%, ff_h264_decode_mb_cabac 2.8% and get_cabac_inline_x86 2.2%. Symbol boundaries changed, so individual percentages are not directly comparable to older inlined code.

The same initial 600-draw estimate was 22.94 fps on the regular kernel, 22.27 on OXOS without sampling and 21.17 on OXOS with the sampler active for part of the run. Those differences are approximately -2.9% and another -4.9%. They include ordinary run variation. A host test, the xemu control checks and profiler timings are not physical-console acceptance.

In a separate 128 MiB xemu image the combined test completed pause, hold, resume, seek and stop on a High clip and a 30 fps Baseline clip. The two native YouTube seeks landed at 95.79 s (25 fps) and 95.00 s (24 fps). xemu had its own test-only entropy configuration. No console build used it.



## Full windows, clean playback and exclusions

The 95.147-second regular-kernel test of the CPU candidate reached 1,990 draws, 79.621 s media time, 20.915 fps, 99.59% busy and 758 starvation events. The 25 fps video's 600-draw rate in this run was 22.84 fps. The faster opening is insufficient to recommend 720p. The 480p30 fast control reached 2,662 new draws in 88.819 s with 88.799 s of media, 92.55% busy, 17.47 MiB minimum free, no late or overflow drops and no audio empty events. After seeking to 95 s it reached 97.13 s at the follow-up. The accounting window ends before seeking. The final post-seek sample resets the wall clock and is excluded from rate calculations.

The clean CPU build uses the same optimized decoder, surface layout and manual resolution selection without benchmark logging. Using the same end-of-window status method for both builds, 720p25 advanced 34.760 s in 40.244 s clean versus 34.802 in 39.833 s instrumented. The 24 fps sample advanced 31.811 in 39.066 clean versus 32.550 in 39.972 s instrumented. The 30 fps control reached 88.948 in 90.456 clean versus 88.628 in 90.066 instrumented. These windows include initial buffering and query latency after the stream request returned. The largest difference in observed speed was about one percentage point in favor of the instrumented run. A single matched pair cannot resolve a small logging cost. No claim about exact clean draw counts follows from the media clock. Neither YouTube source had synthetic IDs. Camera evidence is silent.

The [separate CABAC scheduling experiment](../../../player/pentium3-trial/entropy/ILP7.md) measured 22.665 fps through the opening 600 and 21.720 at the final checkpoint, close to fCache's 22.532 and 21.624. Removing the custom prefetch in fStockColorLayout1344 returned to the installed dashboard after the last saved record at 19.782 s. The cause is unknown. No timing conclusion was drawn from that partial run. The two interrupted tests used different render and memory paths. The checked-in replay instructions leave these experiments out of the default build.

[Capture identities](hdmi.csv) contain checksums and decoded timing. Empty cells denote an unavailable measurement. The cleanMovieSeek row concerns the LAN check described in the [movie results](README.md). The long30 and long25 labels distinguish the sustained windows. Assembly and implementation credits are in the [Pentium III trial](../../../player/pentium3-trial/README.md).
