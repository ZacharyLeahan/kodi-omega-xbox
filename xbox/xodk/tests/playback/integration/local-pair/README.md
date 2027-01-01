# Local 720p comparison on original Xbox

January 1, 2027. [Roadmap #117](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/117) · [SDK review and Redux counters](../../../../../REDUX-UPSTREAM-CANDIDATES.md) · [Files](fixtures.csv) · [All clean observations](observations.csv)

**Use Q3 for local 720p30 on this workload.** Omega delivered every picture at the expected cadence through Q3. Redux lost pictures on all five files. Omega also showed every picture on the denser Q2 trial, but 49 of 1,198 complete intervals were uneven, the longest lasted 83 ms and audio lost 1.045 seconds. Neither player sustained Q2 in real time. The two scenes at Q3 differ by more than 2x in mean bitrate. Avoid a universal bitrate cutoff.

Each cell reports pictures shown out of 1,200 and observed changes per second. Ranges include both clean Redux passes where available. Audio columns show change in source progress relative to elapsed time.

| 40 s excerpt | Mean Mbps | Final Omega | Redux | Omega audio ms | Redux audio ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Peak Q5 | 12.84 | 1200 / 30.00 | 1044–1080 / 25.83–26.89 | +0.25 | -697 to -582 |
| Peak Q4 | 16.11 | 1200 / 30.00 | 1084 / 26.03 | +0.25 | -1897 |
| Peak Q3 | 20.38 | 1200 / 30.00 | 1103 / 25.11 | +0.25 | -4203 |
| Action Q3 | 8.56 | 1200 / 30.00 | 1063 / 26.36 | +1.12 | -602 |
| Peak Q2 | 29.47 | 1200 / 29.23 | 1128–1129 / 23.10–23.28 | -1045 | -9141 to -8857 |

The earlier Omega control also held perfect cadence on the first four and delivered 29.20–29.21 on two Q2 runs. The small Q2 differences do not demonstrate a speedup from navigation changes. For the next local experiment, hold audio and presentation constant and measure decoder time, read stalls and audio queue depth around Q2's long holds before changing playback code.

## What was measured

One 128 MiB Xbox at stock clock, 720p60 HDMI via Cam Link, local E-drive files verified by readback, separate portable titles and profiles. Both players saw the same file for each pair. The official Redux 4.0.0 XBE ran with temporary launch shortcuts. Omega used local movie IDs and a local PlayMedia path for Q2. The network carried control requests only. No profiler, overlay or repeated telemetry queries during scored playback. Startup and exit times are outside the metric.

* Redux 4.0.0 Xodi XBE SHA-256 `16393b9a536890a4dc535e486f8de1d61e30af096f46b8acd1e968d41c66fd31`.
* Control XODK HD Release `59252b5caf`, XBE `857d714c3561ed71c7bb628738e2629f73a1ffa46b3d7179b29ebc8cf2698b09`.
* Final XODK HD Release `4ea9c3017c`, XBE `c002dfe343909ec8c77b9cee2044cc466ca47969f68be4a8999dd5182ab66e09`. Same decoder settings. The follow-up changed navigation and console filtering. Both scored images passed the release audit. An earlier build with an object mismatch was excluded.
* Order by player to limit switches during daytime. Redux Q5, Q3, Q4. Control Q5, Q3, Q4, action, Q2 twice. Redux action, Q2, then repeated Q5 and Q2. Final Q5, Q3, Q4, action, Q2. Rehearsals with a failed shortcut or controller discovery are excluded. This small blocked series cannot establish statistical confidence, full-film reliability, matched resource usage or results for other hardware, transports or codecs.

## Reproduce the excerpts

Use Big Buck Bunny Sunflower from the [open film corpus](../../movies/README.md), [pinned encodes](../../movies/verified.csv) and [stress windows](../../movies/stress.csv). Each file contains 1,200 numbered MPEG-4 Part 2 frames with 48 kHz stereo AAC. The original donor caption predates these encodes. Use the bitstreams for resolution and the complete file sizes for mean rates. The peak window contains the 599.7 s stress point. With FFmpeg 9.0.2, substitute the matching Q5, Q4 or Q3 verified MP4 for input.mp4. For action use Q3 and 417 s. Q2 is a separate exploratory encode using the original numbered master and audio from the Q3 peak excerpt.

~~~sh
ffmpeg -ss 576 -i input.mp4 -t 40 -map 0:v:0 -map 0:a:0 -c copy -movflags +faststart excerpt.mp4
ffmpeg -ss 576 -t 40 -i Bunny.mp4 -i B3.mp4 -map 0:v:0 -map 1:a:0 -filter_threads 2 -vf 'settb=1/30,setpts=N,scale=1280:720:flags=lanczos,setsar=1,format=yuv420p' -c:v mpeg4 -q:v 2 -bf 0 -g 30 -threads:v 2 -r 30 -c:a copy -movflags +faststart Q2.mp4
~~~

## Reading the evidence

[digits.py](../../labels/digits.py) reads source IDs 17280–18479 or 12510–13709 for action. [pairdigits.py](../../labels/pairdigits.py) measures changes between consecutive visible pictures. It excludes the first and last holds. Perfect 30 fps gives 1,198 complete intervals of two display ticks. A longer last-picture hold at exit is excluded. All clean captures had regular 16.667 ms video timestamps, no interior unreadable samples and no detected capture audio gaps. Redux skipped source IDs. Its strict video_timing_valid flag therefore fails on every row. The observed rate describes distinct picture changes at the output, never a continuous sequence of decoded source frames. Counts include missed leading pictures. Raw recordings stay private.

[clockmatch.py](../../labels/clockmatch.py) matches captured sound to the common Q5 source. Audio progress change compares median offsets in the first and last quarters of matched windows, each capped at ten seconds. A negative number means that source audio lost time relative to the capture. It cannot measure absolute lip sync or rule out glitches. See matched counts and uncovered spans in the CSV.

Separate Black-button checks verified Redux CodecInfo and Omega process info. Redux Q5 showed 974 IDs at 23.85 changes/s with the overlay toggled during playback, below both clean passes. The Omega overlay obscured 1,231 samples. Those samples are unreadable and cannot be counted as drops. From first to last readable sample inclusive, the Omega control span grew from 2,409 to 2,539 ticks (+2.17 s). Redux grew from 2,412–2,426 to 2,454 ticks (+0.47–0.70 s). These spans include the end hold and Redux can omit initial pictures. One toggled run each cannot isolate precise overlay cost. Keep these observations separate from clean scores. Neither player has comparable CPU or memory telemetry here.

## Physical navigation and feedback checks

* P2 on the final build opened Consoles in List. Clicking the left stick opened Options. Entering "s" reduced nine labels to Surprise me and Super Nintendo. Left reopened Options and clearing Filter restored nine. Games preserved Filmstrip across relaunch. Right advanced one title, Up opened Options and the platform logo cleared the tab.
* Watch showed 40 seconds, 40.8MB, MPEG-4, 720 HD and stereo for action. A synthetic lowercase-tagged AVI showed 675kB, XviD, 480 SD and MP3 stereo after returning to the shelf. All videos opened in List. Left opened Options, Y cycled to Filmstrip and Up opened Options there.
* Listen Files opened the panel with the stick click in Filmstrip and Left in List. The lab library had no populated albums or songs. Verify those separately.
* Control checks covered FTP session counts and activity on Home. Host tests covered axis noise, replacement of pending input and expiry. Short P2 navigation did not identify a cause for the reported movement. Simultaneous physical and remote input, longer idle, full-size B5, missing-file and rescan behavior remain separate checks. See the [hardware queue](../../../../../HARDWARE-QUEUE.md).
