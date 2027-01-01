# Encoding a Blu-ray movie for original Xbox Omega

See the [playback acceptance requirements](NON-FUNCTIONAL-REQUIREMENTS.md) for sound, synchronization, pacing and reliability checks.

## Start here for the integrated 128 MiB build

See [the later private candidate](BETA2-CANDIDATE.md#complete-movies-on-the-same-release) before choosing a network preset. Local Sintel Q4 passed measurable cadence. Both later HTTP runs stalled on a wired Xbox with a Wi-Fi host. Prefer local playback where continuity matters. The library commands below do not produce the numbered comparison input by themselves. For that use the [exact fixture recipe](xodk/tests/playback/movies/README.md).

Use the [open movie policy](OPEN-MOVIES.md) for tests and demonstrations. The commands below illustrate library settings with approved open films. Use a local copy with picture and sound together and verify source colorimetry before applying these tags. The [fixture preparation and hashes](xodk/tests/playback/movies/README.md#reference-input-preparation) identifies the separately prepared comparison files. Historical private-disc measurements below provide context only.

For a progressive SDR source, try **MP4 with MPEG-4 Part 2 video and stereo AAC-LC**. Select a single audio track, preserve the frame rate and check the crop before scaling. Use the most demanding scene as the first test. A new library encode is a recommendation. The [measured results](xodk/tests/playback/integration/results/README.md) apply to exact prepared files.

| Content | Local disk | Wired HTTP | Why |
|---|---|---|---|
| Full 1280×720, 30 fps | Try Q3 | Start at Q5 | Both the clean local Q3 and wired Q5 [recordings](PLAYBACK-RELEASE.md) showed all 19,037 pictures in order with real audio. Earlier LAN Q3 and Q4 missed audio in the measured player. |
| Cropped 1280-wide, 23.976 or 24 fps | Try Q3 | Start at Q4, move to Q5 if necessary | Full Sintel Q4 and Tears of Steel Q3 passed the motion and sound screens over HTTP at 24 fps. The historical 23.976 fps disc scenes are short tests. |
| Long, grainy or subtitle-heavy feature | Verify size and peak scenes first | Try Q5 or reduce width | A quantizer sets a quality target. It does not bound instantaneous decoder cost. |

A lower number retains more detail. These are alternatives for an offline library, independent of direct YouTube playback. Use a single standard dynamic range, limited-range BT.709 master with square pixels and a stable crop for these examples. No external service is involved. The following commands refuse to overwrite files.

For a 16:9 30 fps master over LAN, keep the full frame as in the Big Buck Bunny Sunflower example. For the local Q3 variant, change `-q:v 5` to `-q:v 3` and choose a new output filename.

~~~sh
ffmpeg -n -i "BunnyWithAudio.mp4" -map 0:v:0 -map 0:a:0 -vf "scale=1280:-2:flags=lanczos,setsar=1" -c:v mpeg4 -q:v 5 -bf 0 -g 30 -threads:v 2 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -profile:a aac_low -ac 2 -ar 48000 -b:a 192k -movflags +faststart+write_colr "movie-lan-q5.mp4"
~~~

For 23.976 or 24 fps material, measure the active picture first. This 24 fps Sintel Blu-ray example uses a 1920×818 crop and yields 1280×546.

~~~sh
ffmpeg -n -i "00000.m2ts" -map 0:v:0 -map 0:a:0 -vf "crop=1920:818:0:130,scale=1280:-2:flags=lanczos,setsar=1" -c:v mpeg4 -q:v 4 -bf 0 -g 24 -threads:v 2 -pix_fmt yuv420p -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv -c:a aac -profile:a aac_low -ac 2 -ar 48000 -b:a 192k -movflags +faststart+write_colr "movie-scope-q4.mp4"
~~~

To test 90 seconds, put `-ss HH:MM:SS -t 90` after the input. This decodes the lead-in and avoids starting a transport stream between reference pictures. Check start and end alignment with the master. Use direct private numeric IPv4 HTTP with byte ranges and a lowercase `.mp4` filename for the measured LAN path. Other protocols and names can select a different reader. Keep authenticated services on trusted networks. Check FATX size before copying a feature.

## Conservative 720-wide fallback

For a progressive 23.976 fps film on a standard 1080p SDR Blu-ray, start at **720 pixels wide**, keep the source frame rate and use MPEG-4 Part 2 video with stereo MP3 in an AVI. Crop the black bars first. A scope film can then use 720×302, while a 2:1 film uses 720×360. **720p** means 720 lines high and is a different workload. A 60 Hz TV normally displays each film frame across several refreshes.

## Encode a difficult scene first

Use a feature remux that preserves the disc's original compressed picture and audio. Keep that file as the master. Inspect streams with `ffprobe -hide_banner "00000.m2ts"`. Choose the intended language and check whether subtitles are necessary. The example assumes a square-pixel BT.709 SDR source with the main audio first. If there are several tracks, change `0:a:0` to the correct audio stream. HDR and interlaced material need their own conversion decisions.

Check several bright scenes for constant black bars. For example, `ffmpeg -i "00000.m2ts" -ss 00:04:00 -t 20 -vf cropdetect -an -f null -` prints candidate crop rectangles. Preview the result, including credits and captions. The example uses the open Sintel edition above. Replace its crop for your source or remove it for a full-frame picture.

Run this as a single command with an FFmpeg build that includes the native MPEG-4 encoder and libmp3lame. Pick a demanding 90 seconds with motion, grain or rapid cuts.

```sh
ffmpeg -n -i "00000.m2ts" -ss 00:04:00 -t 90 -map 0:v:0 -map 0:a:0 -vf "crop=1920:818:0:130,scale=720:-2:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt601,setsar=1" -c:v mpeg4 -vtag XVID -pix_fmt yuv420p -bf 0 -mbd rd -trellis 2 -cmp satd -subcmp satd -qmin 1 -q:v 2 -c:a libmp3lame -ac 2 -ar 48000 -b:a 192k "movie-test.avi"
```

The command keeps the source cadence, rounds the scaled height to an even number, and selects one video and one audio stream. Use an adjacent `movie-test.en.srt` for English text subtitles, or render required Blu-ray bitmap subtitles into the picture during conversion. Check their placement after cropping. The historical *Parasite* encode included English subtitles over Korean audio.

## Choose the full-film settings

The following private-disc results are historical. Keep those personal files and recordings out of the shared test corpus. Use the open movie commands above for new tests.

| Physical Xbox test | What to take from it |
| --- | --- |
| *Babygirl*, 720×360, quality 2 | A demanding 90-second segment delivered all 2,158 marked source frames with zero audio underruns. Quality 2 is a practical first encode. |
| *Parasite*, 720×302, quality 1 | Two 90-second scenes each delivered all 2,158 marked frames with zero underruns. The installed full encode was 3,703,212,188 bytes. Try `-q:v 1` for more detail if the film fits and the console passes both scenes. |
| *Parasite*, 1280×536 | Some constant-quality trials missed frames. A bitrate-limited variant passed both short scenes and an eight-minute test with all 11,509 marked frames and zero underruns. This is a scene-tested alternative, with full-feature retail verification still open. |

To try the wider variant, use `scale=1280:-2`, replace `-qmin 1 -q:v 2` with `-b:v 3900k -maxrate 7200k -bufsize 1800k -g 48 -qmin 2`, and keep the rest of the example. Compare motion and fine dark detail against the 720-wide version on your TV. A larger picture can lose texture under a bitrate cap.

Play each sample from the Xbox hard drive with sound. Check a second difficult scene, seek forward and back, stop, and resume. For instrumented tests, compare presented frames and audio underruns with the source and capture cadence. The physical encode trials above used 720×480 HDMI at 60 Hz. Once satisfied, remove `-ss` and `-t`, choose a new output filename and encode the feature. Check that the file is **under 4 GiB** for FATX. Quality-based size varies with grain, duration and scene complexity. Validate the completed file with `ffmpeg -v error -xerror -i "movie.avi" -map 0:v:0 -map 0:a:0 -f null -` and test late-film playback on the console.

## A 1280-wide option for the 128 MiB console

For the experimental timed-presentation build, try **MPEG-4 Part 2 Simple Profile in MP4**, progressive 4:2:0, no B frames, a 24-frame GOP and stereo AAC-LC at 48 kHz and 192 kb/s. Keep 24000/1001 fps when that is the source cadence. Lower quantizers retain more detail and can greatly increase bitrate. Start at Q4 for LAN or Q3 locally and test the most demanding scene before encoding a feature. Use Q5 if the LAN struggles. These are scene-tested recommendations at a 1280×720 display setting. A full-height 1280×720 picture requires more work than either crop.

| Scene | Local | HTTP LAN | Picture quality against the 1280-wide reference |
| --- | --- | --- | --- |
| *Parasite*, 1280×536 | Q2 | Q2 for throughput, Q3 for steadier motion | Q2 97.45 VMAF, Q3 96.45, Q5 93.17 |
| *Babygirl*, 1280×640 | Q3 | Q4 | Q3 93.12 VMAF, Q4 90.09, Q5 87.99 |

Of the three original settings, only Q5 passed locally and over LAN on **both** films. Additional disc encodes produced the results above. The longest *Parasite* LAN presentation interval was 189 ms at Q2 and 79 ms at Q3. *Babygirl* Q2 needed nearly 94 seconds for 90 seconds of movie from local storage. Q3 played locally, but its 18.34 Mb/s peak coincided with an unreliable LAN result. Q4 peaked at 12.02 Mb/s and played in real time over LAN. Peak here means 24 consecutive frames. These numbers do not establish a universal bitrate limit.

This sample encodes 90 seconds of the open Sintel source at Q4. It uses 818 active rows starting at row 130. Choose a new output filename and verify your stream mapping. The older private measurements used their own source-specific crops, audio and subtitles. The example creates fresh AAC from the selected track.

~~~sh
ffmpeg -n -i "00000.m2ts" -ss 00:04:00 -t 90 -map 0:v:0 -map 0:a:0 -vf "crop=1920:818:0:130,scale=1280:-2:flags=lanczos:in_color_matrix=bt709:out_color_matrix=bt709:in_range=tv:out_range=tv,setsar=1" -c:v mpeg4 -q:v 4 -bf 0 -g 24 -pix_fmt yuv420p -colorspace bt709 -color_range tv -color_primaries bt709 -color_trc bt709 -c:a aac -profile:a aac_low -ac 2 -ar 48000 -b:a 192k -movflags +faststart+write_colr "hd-test-q4.mp4"
~~~

Check that the decoded picture reports BT.709 limited range. The original Q5 clips had no matrix tag. An untagged Part 2 stream can select the player's BT.601 fallback. The Q2 to Q4 comparisons wrote MP4 color metadata explicitly. When using the older untagged AVI recipe, keep its BT.601 conversion.

**Plan for file size.** For a two-hour movie on FATX, 4 GiB corresponds to about 4.77 Mb/s for the entire file. Budget less than 4.5 Mb/s for video after audio, container overhead and some margin. Even a passing scene can predict a file too large for the disk. Check the actual finished size, keep the master intact and use a lower bitrate, smaller picture, separate parts or LAN storage where appropriate.

Read the [physical tests and measurement limits](xodk/tests/playback/film/README.md) before treating a short scene as a full-film result. The 720-wide AVI recipe remains the conservative choice for older builds and hard-to-decode sources.

## Full movies on the experimental player

The following results apply to the **128 MiB, regular-kernel experimental XODK build**. They extend the scene tests with [18 complete physical runs](xodk/tests/playback/movies/README.md). Each file used MPEG-4 Part 2 in MP4 with its prepared stereo AAC audio. Every run delivered every source picture. Four LAN runs still missed sound. The table uses the stricter sound result. Lower Q means higher quality. Each quality and route has one full run.

| Film and compressed picture | Highest quality screened on disk | Highest quality screened on direct HTTP LAN | Practical recommendation |
| --- | --- | --- | --- |
| Big Buck Bunny, 1280×720 at 30 fps | Q3 | Q5 on the [combined counter build](xodk/tests/playback/lan/combined/full/README.md) and [clean integration](xodk/tests/playback/integration/results/README.md) | Prefer disk. On the original test build Q3, Q4 and Q5 all missed audio. The later LAN result has little CPU margin. |
| Sintel, 1280×546 at 24 fps | Q3 | Q4 | Use Q5 for more LAN reserve. Busiest five seconds were 99.84% busy at Q4 versus 88.61% at Q5. |
| Tears of Steel, 1280×572 at 24 fps | Q3 | Q3 | Q3 passed both routes. Q4 gives more headroom for a similar film. |

**For a 24 fps scope movie**, try Q3 on disk or Q4 over wired HTTP. Start at Q5 on a busy network or with a more demanding picture. Check the encode for visible damage before accepting it. For a 30 fps full-height movie, test local Q3 first and include fine detail, motion, cuts, fades, titles and scrolling credits. Even the quietest average can hide a demanding section. Avoid using only the highest bitrate second to judge playback. On the original build the five uneven display intervals in Big Buck Bunny Q5 over LAN clustered near 561 seconds, almost 39 seconds before the bitrate peak. The mixer totals cover the entire monitored run and cannot locate the sound gaps.

**One additional full-length comparison.** The original Q5 Bunny file over direct HTTP lost 64 ms of mixer output on the first measured build. The combined measured build delivered all 19,037 pictures and zero mixer losses. Every picture held for two refreshes. Five full seconds still occupied the entire CPU. This counter result applies only to the [combined candidate](xodk/tests/playback/lan/combined/README.md), which has not qualified the other eight encodes. Keep Q5 as the first wired test for similar 720p30 loads. Avoid promising full-speed playback from bitrate alone. [Scene-dependent quantization](xodk/tests/playback/zones/README.md) is a separate host study and did not supply this movie.

In the 1280-wide command above, use about one second between keyframes (`-g 24` at 23.976 or 24 fps, `-g 30` at 29.97 or 30 fps). Keep the real rate, progressive yuv420p, no B-frames and no quarter-pixel motion. Preserve the correct crop and matrix. Do not stretch a scope film to 720 lines. Preserve your source master. The tests above used exact 24 and 30 fps. They do not qualify every possible fractional cadence, subtitle mix, surround track, full-length commercial feature, network protocol or stock 64 MiB console.

For offline library preparation, [our scene experiment](xodk/tests/playback/zones/README.md) shows how to substitute verified closed sections at a different quantizer without changing audio or timestamps. It requires matching timing and compatible bitstreams. Never choose a zone from saturated VMAF alone. Keep this separate from native YouTube playback.

## What the Xbox player does to sustain playback

* The XODK build uses a Pentium III MMX inverse transform and optimized half-pixel motion compensation for MPEG-4 Part 2. The NV2A GPU samples the decoded Y, U and V planes and converts them to RGB, saving CPU work on each picture. [FFmpeg build and patches](xodk/player/build-ffmpeg.sh)
* The player releases library artwork before decoder startup. For interleaved MPEG-4/MP3 OpenDML AVI, compact audio and video indexes retain every video keyframe. Kodi requests them under a 64 MiB title budget and for files larger than 2 GiB. The player also uses the precise resume bookmark and continues showing video if audio ends first. [Audio index patch](xodk/player/avi-compact-index.patch) · [Video index patch](xodk/player/avi-video-index.patch) · [Xbox player](port/xbmc/cores/NXDKPlayer.cpp)
* Koos’s separate MPEG-2 path accepts progressive 4:2:0 video and stereo MP2 in a program stream. The fork handles sparse picture timestamps, sizes the queue to available memory and respects the signaled color matrix. A 720p30 test showed all 1,800 pictures on a 64 MiB xemu guest. This result applies to that decoder and clip. [MPEG-2 player](port/xbmc/cores/XboxMpeg2.cpp)

See the [Xbox build guide](README.md) to enable FFmpeg and the [Omega comparison](OMEGA-PARITY.md) for the current playback and resume results.
