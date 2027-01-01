# Full-movie trials on a 128 MiB Xbox

This is the complete-run series in [the engineering journal](../../../../PLAYBACK-JOURNAL.md). Each input is one of the [nine byte-identified films](../vlc/inputs.csv) with original sound in the supplied encode. [Attribution and licence](CREDITS.txt). [Rules fixed before the series](criteria.md). The [technical ledger](../../../../VIDEO-OPTIMIZATION-LEDGER.md) relates this to the earlier decoded-frame and emulator controls.

## Reference input preparation

The [open movie policy](../../../../OPEN-MOVIES.md) and [credits](CREDITS.txt) cover all three films. Compare the [five extracted master SHA-256 values](masters.sha256) before encoding and the [nine final files](verified.csv) before comparing results. A manifest URL can change. The [library examples](../../../../BLURAY-ENCODING.md) assume one source with sound. The benchmarks used separate sources where the numbered demo or live-action input needed the matching soundtrack.

| Picture | First audio track | FPS | Height | Trim samples | End sample |
|---|---|---:|---:|---:|---:|
| Bunny.mp4 | BunnyWithAudio.mp4, Sunflower | 30 | 720 | 3,200 | 30,459,200 |
| 00000.m2ts | Same Sintel Blu-ray stream, English 5.1 | 24 | 546 | 0 | 42,624,000 |
| Tears.mp4 | Official Blender 4K WebM in the hash list | 24 | 572 | 144 | 35,232,000 |

For Q4 and Q5, the Bunny and Tears pictures were first encoded on a constant clock with `settb=1/FPS,setpts=N,scale=1280:HEIGHT:flags=lanczos,setsar=1,format=yuv420p`. The temporary audio was replaced with the real track while copying the encoded video. Sintel used `crop=1920:818:0:130,scale=1280:546:flags=lanczos,setsar=1,format=yuv420p` and the original video timestamps. Both quantizers shared the filtered picture via `split=2`. Use `-filter_complex_threads 2`, then per output `-c:v mpeg4 -q:v Q -bf 0 -g FPS -threads:v 2 -r FPS`. Add `-colorspace bt709 -color_primaries bt709 -color_trc bt709` for Sintel.

Map the first audio stream from the named source. Substitute the sample counts without commas in `-af "aresample=48000:out_chlayout=stereo,atrim=start_sample=TRIM,asetpts=N/SR/TB,apad,atrim=end_sample=END" -c:a aac -profile:a aac_low -b:a 192k -movflags +faststart`. These offsets align these particular masters. Do not apply them to other files. Q3 was a separate pass from each original picture using the same crop where applicable, then the constant clock filter above, `-filter_threads 2` and the Q4 audio copied unchanged. Verify audio packets with `ffmpeg -i INPUT -map 0:a:0 -c copy -f hash -hash sha256 -`. Re-encodes from different releases can differ. Use exact hashes for a matched comparison.

## Evidence and method

* [movies.csv](movies.csv) records one natural end, worker teardown and return to idle per row. L is a verified copy on the original Xbox drive. N is byte-identical plain HTTP over wired LAN, single private server, byte ranges supported, no transcoding. B is Big Buck Bunny (1280×720p30), S is Sintel (1280×546p24), T is Tears of Steel (1280×572p24). The digit is the Part 2 Simple Profile quantizer. Sound is stereo AAC at 48 kHz. Playback preserved aspect and original frame rate at 720p60 output.
* Use the same XBE per pair. The first series uses f9ca3be1, Release code with [the display meter](../meter/README.md), audio probes, a temporary hash command for the nine fixed movie names and a lab clock hook. All were on physical 733 MHz hardware with the regular kernel, no OXOS, no continuous requests. The [candidate recipe](../release/README.md) reconstructs the relevant feature choices from 9dd70f663995. Build measured and ordinary separately. Local binaries, original media, recordings and raw diagnostic files stay private.
* Stage with an isolated writable E-drive profile. Verify both local XBE and media digests against the transferred copies. Set 720p60, disable resume, open at the beginning, let the movie run untouched and query only after its duration plus seven seconds. If still playing, wait for the actual end. Verify the title and a fresh complete screen dump before another open. The player records up to 24,000 events. For longer source movies implement a segmented ring or discard the result on overflow.
* [stress.csv](stress.csv) measures intervals from the first picture through the last boundary, so 31 timestamps at 30 fps span one second. It covers the reported one-second compressed bitrate maximum, action, high residual demand, least idle and objectively slowest passes. The first and last points of a window can be shared. CPU comes from elapsed minus idle. A fully busy short window means minimal margin, even when prior buffered pictures prevent lateness.
* [intervals.csv](intervals.csv) stores **every deviation** from an exact two-refresh (30 fps) or alternating three/two-refresh (24 fps) sequence, indexed from gap zero between pictures 0 and 1. Report ordinary lengths and phase separately. Median and percentiles use a nominal 60 Hz clock, with observed refresh used for speed. The last picture has no next onset. Missing timestamps and duplicates invalidate an exact movie result. The [auditor](audit.py) reconstructs all intervals and independently recomputes the cadence, rates, per-film holds and mixer deficits. It cannot independently verify a console's original counter readings.
* The mixer counts missing stereo sample **frames** while source playback is active. Device events and an empty software queue are different observations. `av_est` is an APU-adjusted approximation in ms. The RPC acknowledgment is separate from the player open-to-scanout estimate. [Cam Link analysis](../meter/hdmi-observations.md) preserves capture discontinuities. Compare console time and paired digital sound with the same excerpt. Do not infer output calibration from a matching source clock.
* [quality.csv](quality.csv) uses the supplied scaled masters and [every fourth source frame](../meter/quality.py). Each row compares the encode to the reference before console playback. VMAF can cap at 100 in moving credits while SSIM and PSNR differ. It cannot prove the player showed a picture or emitted a sample.

From this directory run `python -B test-grade.py` and `python -B audit.py`. For new private traces run `python -B grade.py FILMS RUN.json [RUN2.json ...] --out NEW_DIRECTORY`. FILMS supplies verified.csv and bitrates.csv. Use the same stem for each adjacent .bin. See [example-record generator](test-grade.py) for the required receipt fields, source fingerprint and trace digest. Then run `python -B audit.py NEW_DIRECTORY`.

## Opening matched pair

Local Q3 Big Buck Bunny showed every picture with all 19,036 holds at 33.33 ms. The two full runs shared XBE, file checksum and 19,037 unique timestamps. On disk, even [594.7,604.7] s averaged 30.000 fps. The corresponding LAN window reached 25.496 fps with 100% CPU. Its full-run wall excess of 7.336 seconds is close to the mixer's 7.339 seconds of missing stereo samples. The longest timed demux call took 11 ms including synchronous reads. This timer does not measure individual socket receives. The server delivered one complete linear body between two short probe requests. This is a computation and delivery scheduling problem worth isolating from a network disconnect.

Windows companion captures of the disk action and late credits each contained 1,501 frames. Digital sound progression varied by 2.1 and 1.1 ms respectively. Apparent video lead was 56 ms in both excerpts. The corresponding LAN action captured a roughly 149 ms loss of progress near 428 s. One 1.024 s audio window matched an unrelated repetition 16 s away. The adjoining offsets agree on either side, so that isolated jump is ambiguous and excluded from any drift claim. The late LAN capture found fewer reliable matches. Use the physical mixer deficit as the direct sample-loss observation.

## Sintel Q3 highlights the audio gate

The 888 s film is 1280x546 at 24 fps on 720p output. On disk, all 21,311 consecutive holds had the correct 3:2 phase and the mixer filled all checked samples. On LAN, all 21,312 pictures still reached scanout. A 23.9827 fps average hides 30 short mixer requests worth 640 ms, seven 66.67 ms holds and seven 83.33 ms holds. The 865.167 s bitrate peak ran at 24.000 fps and 85.51% busy locally versus 22.857 fps and 100% busy on LAN. Natural completion worked both times.

[Companion excerpts](excerpts.csv) preserve the capture digest and both good and uncertain matches. Use [the HDMI matcher](../meter/hdmi.py) on each private clip, then `python -B excerpts.py PRIVATE movies.csv NEW.csv`. PRIVATE contains receipt JSON, MP4 recordings and adjacent .av.json files. The first recording uses the run label, then extra1 and so on. The table excludes additional manual captures. Time is requested wall offset from Open. For audio, report the span of window offsets and the span after removing the lowest and highest tenth. This tracks source progress in the recording. A slow clock or missing audio can change that value while video follows the same pace. Lead compares pictures against locally matched sound. It includes device and capture path latency. Review flags aid inspection and never override the console counts.

In three consistent Sintel excerpts, the video led the matched audio by 64 ms and sound progressed within 2.1 ms. The 850 s LAN excerpt had a capture video gap and a 469.3 ms sound offset span. Use console measurements for cadence there. The total mixer shortage and the excerpt's offset change cover different intervals.

## Tears of Steel Q3 passed both transport checks

The 1280x572 film ran at 23.9997 fps on both routes. All 17,616 pictures and 17,615 alternating holds were present. Local and LAN CPU busy averaged 57.95% and 61.28%. At peak bitrate around 593.708 s the corresponding one-second values were 72.36% and 85.79%. Neither route recorded mixer shortages, device starvation or an application queue-empty event. The four 25 s receiver excerpts found 47 audio matches each and no timestamp gaps. Their sound offset spans were at most 3 ms. Median apparent video lead varied from 48 to 60 ms. Absolute lip sync needs a calibrated path.

This completes six consecutive full-film Q3 trials on a single running title. All six returned to idle and every run presented every source picture. Four passed the movie screening gates. Check the two LAN failures above before recommending a common setting.

## Big Buck Bunny Q4 improves LAN speed but still loses audio

Disk delivered all 19,037 unique PTS with 19,036 correct two-refresh holds and no missing mixer frames. CPU busy fell from 72.96% at Q3 to 70.04% at Q4. At both qualities this particular 1280×720p30 title still needs essentially the entire processor for portions of the credits. At Q4 even the ten-second window around peak bitrate ran at 98.31% busy on disk.

LAN delivered the same picture count with 99.233% nominal holds and 29.8695 fps. It passes the declared speed and hold tests. It misses 134,144 checked mixer frames at 48 kHz, or 2.795 s. The earlier Q3 run missed 7.339 s. The Q4 LAN excerpt at requested time 584 s contains no capture gaps, yet sound falls behind wall time by about 1.28 s across the excerpt. Local sound offsets span 2.1 ms with a median apparent picture lead of 56 ms. These observations distinguish lost playback progress from a capture reset.

## Sintel Q4 clears the LAN mixer gate

All 21,312 pictures and 21,311 correctly phased intervals reached scanout on each route. Zero empty-queue observations, zero mixer shortage and zero device underruns. First scan estimates were 647 ms local and 779 ms LAN. At 865.167 s the peak second used 78.64% and 98.20% respectively. Another LAN interval starting at 830.375 s used 99.84% over five seconds. This leaves very little margin despite only 53.24% mean CPU busy. Both 25 s Cam Link excerpts were continuous, with 47 matched sound windows each and offset spreads of 2.3 ms. Median apparent video lead was 60 ms on disk and 68 ms on LAN. The 1280×546 encode preserves the widescreen picture. It does not establish the cost of a full 1280×720 raster.

## Finish the six Q4 full-film trials

Tears of Steel Q4 delivered all 17,616 pictures and all 17,615 holds in phase on both routes. Mean CPU busy was 54.81% local and 56.80% LAN. The peak bitrate second used 68.94% and 74.35%. Both excerpts contained 47 continuous sound matches. Their offset spreads were 2.1 ms and 2.3 ms. All six Q4 workloads completed naturally on one boot. Only LAN Big Buck Bunny Q4 failed the movie gates.

## Find a 64 ms audio deficit inside a 29.998 fps run

Disk held all 19,036 intervals correctly with zero mixer misses. LAN presented all 19,037 pictures, but five holds departed from the target between indices 16,823 and 16,858 around 561 s. Three short mixer requests sum to 3,072 sample frames, or 64 ms. The credits at 586–605 s and the 599.6 s bitrate peak ran at 30 fps. Both captured intervals, at requested offsets 417 and 584 s, missed the earlier problem. All four continuous 25 s captures have sound offset spans of 2.1 ms or less. The full trace remains decisive.

## Measure the reserve from Sintel Q5

Both complete Sintel Q5 runs held all 21,311 intervals in phase, with no queue, mixer or device shortages. Mean busy was 48.17% on disk and 51.14% on LAN. At peak bitrate it reached 72.07% and 86.20%. The busiest LAN five seconds used 88.61% instead of 99.84% at Q4. Both 25 s excerpts requested at 191 s had 47 sound matches and an offset spread of 2.1 ms. Median apparent video lead was 64 and 60 ms.

## Complete all eighteen full-film trials

Tears of Steel Q5 held all 17,615 intervals in phase on each route, with 52.26% CPU busy locally and 53.86% over LAN. The bitrate peak used 64.89% and 70.66%. Both receiver excerpts had 47 sound matches, 1.1 ms offset span and no timestamp gaps. Across the complete matrix all 347,790 expected pictures reached scanout. All eighteen finished naturally. All nine local runs and five LAN runs passed. LAN Bunny failed at all three qualities, and LAN Sintel at Q3. None of these results alone qualifies the ordinary Release image.
