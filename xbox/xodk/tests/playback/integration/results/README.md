# Physical acceptance evidence, 1 January 2027

[Replay procedure](../README.md) · [Blender Foundation and Sunflower credits](../../movies/CREDITS.txt) · [Source digests](../../vlc/inputs.csv) · [Counter build](../../lan/combined/full/README.md)

The Windows companion recorded the physical Xbox through the Cam Link with its paired stereo input, preserving receiver timestamps. The Xbox used the regular kernel, a 733 MHz CPU and 128 MiB of memory. We used one scratch title, an isolated portable profile, a direct S3 receiver and a private HTTP byte-range server. The XBE and the serving host were checked against the recorded file digests. Captures and private execution logs stay outside the repository.

## Build identity

[Builds](builds.json) records SHA-256 of the PE, XBE, executable section, shared decoder objects and fresh dependencies. The HD builds selected `KODI_XBOX_HD_MENUS=ON`. SD used OFF. These were ordinary single-config Release builds with XODK v0.1.16-BETA, LLVM 21.1.8, NASM 3.02, Ninja and Windows Python 3.12.10, built under MSYS2 with a preinstalled SDK. All code targeted Pentium III. No xemu entropy, OXOS sampling, playback counters, format selector, forced clock or manual relink. Main was separately linked at the recorded revision with the plain HTTP layout and the same display setting. Its unmodified executable is the comparison baseline.

The first integration used the existing n9.1 prefix. A separate clean application build with freshly compiled n9.1 archives matched its executable section byte for byte. Whole-file digests differ. HTTP and checksum object hashes include build-specific information. Their disassembly and relocations passed the same pinned comparisons. The watchdog revision changed player code. Its executable section matched across both prefixes, distinct from the earlier image. See the [ordinary build](../../../../../README.md#xodk-application) and [audit](../README.md).

## Read the tables

* [Films](films.csv) records exact identities. N means wired HTTP, L means disk. B, S and T identify Big Buck Bunny, Sintel and Tears of Steel, followed by the MPEG-4 Part 2 quantizer. The last two memory samples are available bytes while idle before and after the movie. The RPC acknowledgement and the first post-capture idle check are in seconds after the call. Neither measures first picture or movie duration. No in-flight requests during these films.
* [Bunny](bunny.csv) scores every readable source number on the 720p60 recording. Counts exclude the potentially clipped first onset and last hold for interval statistics. The holds column groups observed intervals by refresh count. The ideal count further requires consecutive source IDs. Source speed measures elapsed media time over receiver time. Rate measures actual visible changes per second. A correct mean rate alone cannot pass the test.
* [Clocks](clocks.csv) measures picture time minus matched audio time in ms. Positive means picture leads. Progress change compares audio advancement to receiver time between the first and last matched regions. It includes any whole-player slowdown. A large slowdown on main does not imply the two streams separated by that many seconds.
* [Sound](sound.csv) tests 16 ms windows every 4 ms on aligned audio, after allowing for gain and 2 ms timing uncertainty. Quiet material and unreliable alignment are excluded. A loss greater than 24 dB counts as a hit. Adjacent hits overlap. The positive control injects a 21.33 ms mute in RAM. The test cannot count internal mixer or device underruns, rule out shorter defects or calibrate HDMI delay.
* [Controls](controls.csv) records two additional opens, forward and backward seeks, pause, resume and Stop per pair. Observe progress in the recording independently of acknowledgements. Stop uses direct S3 B. The acknowledgement includes the controller helper, and label loss is checked against a separate idle query. Full-film and control captures are separate.

## Matched LAN comparison

Both runs used the same 383,328,970-byte Q5 MP4 with 48 kHz stereo AAC, hardware, 1280×720p60 output, source host and network. The server recorded an uninterrupted response through the last byte in each run, alongside short probing requests. All labels between the endpoints were readable. All saved receiver intervals were 16.667 ms to three decimal places and the decoded audio timestamps had no gaps over 15 ms.

| Observation | Clean main, `5da0f88d57` | Clean integration, `852b8e1c65` |
|---|---:|---:|
| Source pictures observed | 18,646 / 19,037 | 19,037 / 19,037 |
| Consecutive, two-refresh intervals | 8,283 / 18,644 | 19,035 / 19,035 |
| Media span of 634.5 s on receiver | 662.664 s | 634.497 s |
| Hold p50 / p95 / p99 / worst, ms | 33.333 / 50 / 66.666 / 1,233.328 | 33.333 throughout |
| Holds at least 100 ms | 67 | 0 |
| Matched audio windows | 1,165 / 1,251 | 1,241 / 1,269 |
| Deep-mute hits / tested windows | 29 / 93,408 | 0 / 113,025 |
| Median / p95 apparent picture lead, ms | 43.13 / 61.29 | 39.52 / 46.45 |

The clean integration clock matches span source 0.633 to 634.133 s with up to 3 s between matches. Observed lead ranged from 32.395 to 47.693 ms. Apparent audio progress changed by +15.75 ms relative to receiver time. This cannot establish the calibrated 50 ms bound. Separate measured XBE `dc2881a7` reported no loss in 30,438,400 monitored mixer frames, no APU drops or underruns, 69.43% CPU busy and 25.62 MiB minimum sampled free memory. Only that image carried those counters.

An independent check of the two LAN control cycles found a visible first picture within 963–991 ms, four seek landings within 28 ms of target after 910–1,404 ms and visible resumption within 109 ms. Both stops returned to idle. The server accepted range changes. One run of each full film is evidence for the named inputs and build. It cannot certify arbitrary feature-length content.

## Final hardware candidate after the renderer timeout fix

Rebuild `9b89aaaaae` with the [documented inputs](../../../../../README.md#xodk-application), the same optional service libraries, the matching revision visible to Git and its commit time as `SOURCE_DATE_EPOCH`. Keep the same Git abbreviation length (10 characters for these builds). Confirm the expected input digests, CPU flags and objects on every build. The clean export without Git produced XBE `3b0ba9ab`. Its generated `CompileInfo.cpp` returned an empty revision. Repeating the ordinary build with the matching Git metadata reproduced the entire hardware XBE **34925dafb7f285bb10b825d77d982192cb4af8a3a36d64cc42d815a592472bd6** byte for byte. The unstripped PEs still differed. The packaged image and linked kernel checks are the comparison points. A different source revision will change at least the embedded version.

The complete Q5 recording `finalB5` shows 19,037 ordered labels, 19,035 consecutive two-refresh intervals, zero holds ≥100 ms, no capture timing gaps and 1.000004× speed. The audio screen found no deep mutes in 112,962 comparable active windows. It excluded 42,571 quiet and 8,391 uncertain or outside windows. Of 1,269 clock windows 1,241 matched. Apparent picture lead was 44.86 ms median, 51.81 ms p95 and 59.17 ms maximum. Median lead across the first and last 20 matches changed from 52.03 to 38.66 ms. This remains an uncalibrated measurement.

Both additional opens reached a first visible picture in 951–982 ms. All four forward and backward seeks progressed within 28 ms of the requested position after 921–1,353 ms. Both pauses held, both resumes progressed within 135 ms and both B presses led to idle. The main control and both successful integration images share the same source hash. The two integration runs are different builds.

## Scope films over wired HTTP

The same final HD candidate played both full movies with their real stereo audio. The HTTP server sent each full file. Both opened after a prior movie, reached natural idle and left the title usable for another open. The Cam Link files had no detected video or audio timestamp gaps. Use the [motion and sound method](../films/README.md) with offset 0. Ambiguous source frames, static sections and intervals without reliable audio timing are excluded. The counts below describe distinguishable picture holds. We cannot infer exact full-film delivery from them.

| Result | [Sintel Q4](finalS4.json) | [Tears of Steel Q3](finalT3.json) |
|---|---:|---:|
| Encoded dimensions at 24 fps | 1280×546 | 1280×572 |
| Distinct source candidates / encoded pictures | 16,344 / 21,312 | 14,144 / 17,616 |
| Verified two- or three-refresh holds | 15,482 / 15,482 | 12,590 / 12,590 |
| Alternating adjacent pairs | 15,309 / 15,309 | 12,242 / 12,242 |
| Matched sound / windows | 1,722 / 1,819 | 1,433 / 1,511 |
| Deep-mute hits / active windows | 0 / 147,779 | 0 / 176,262 |
| Median / p95 apparent picture lead, ms | 33.76 / 45.40 | 44.57 / 55.04 |
| Audio progress change against receiver time, ms | +22.75 | +18.625 |

[Peak checks](peaks.csv) use the one-second video peaks in the prepared bitrate inventory. For each capture take consecutive holds with starting source time in the half-open interval from the listed start to one second later. Count two ticks at 30 fps and two or three at 24 fps. A missing or ambiguous observation contributes neither ticks nor a normal hold. Sintel yielded all 24 holds at the 28.78 Mb/s peak and all 480 in source seconds 855–875. Tears of Steel yielded 17 of 24 at 21.93 Mb/s. All 17 followed the expected timing. On the Bunny Q5 peak at 22.51 Mb/s, main required 68 ticks to show 30 transitions, versus exactly 60 on both integrated builds.

## Final local playback during network loss

After the three LAN films, the second staging of the 607,868,280-byte Q3 test file took 231.07 s including the full FTP readback. The earlier transfer with verification took 159.77 s. Both original and returned content matched the same SHA-256. A new FTP connection then timed out before Play. HTTP control and a separate connectivity check timed out too. All four direct receivers still worked. We used the controller to select the verified disk file in Watch and choose Play from beginning at the visible resume prompt.

`finalB3` is the resulting HDMI recording. Every one of 19,037 labels was visible with 19,035 complete two-tick intervals. The 35.48 Mb/s peak passed at 30 fps. There were no deep mutes in 112,766 active windows. Apparent picture lead was 55.20 ms median and 61.42 ms p95. The final recorded and independently refreshed Watch screens both showed the watched item after EOF. Blanks in the control and memory fields reflect the offline launch. There was no rehash over the disconnected network. Identity follows from the verified running title, uninterrupted session, file hash, visible choice and subsequent restored-dashboard check.

The network remained unavailable until Exit. The installed dashboard booted and matched the saved XBE hash. A normal launch of the same temporary XBE restored control access. The two post-relaunch local opens took 784 and 830 ms to visible picture. All four seeks progressed after 776–1,249 ms. Three exceeded one second. Both pauses, resumes and stops passed. The observed outage followed bulk FTP. Neither the decoder nor a specific SDK defect has been established as its cause.

## Companion tests

[Codec controls](charts.csv) use L for local disk and N for wired HTTP on the final HD Release. All six reached idle. The MPEG-2 Main file lasted 20 seconds, had B pictures and MP2 audio. The AVC Constrained Baseline and High tests used 20 and 60 seconds respectively with AAC. All were 1280×720 at 24 fps with the generated tone. The two H.264 files differ in more than entropy coding. The [analysis](../chart.py) excludes the first onset, distinguishes unique presentation from speed and counts power dips in the interior capture audio. The low-block count cannot identify mixer losses.

| Codec | Pictures each route | Visible fps, disk / LAN | Two- or three-tick holds, disk / LAN | Best 3:2 phase, disk / LAN | Low blocks, disk / LAN |
|---|---:|---:|---|---|---:|
| MPEG-2 Main | 480 | 24.00 / 24.04 | 439 / 443 of 478 | 361 / 243 of 478 | 0 / 0 |
| AVC Constrained Baseline | 480 | 24.00 / 24.00 | 478 / 478 | 478 / 478 | 0 / 0 |
| AVC High | 1,440 | 21.90 / 21.54 | 1,340 / 1,304 of 1,438 | 889 / 899 of 1,438 | 11 / 12 |

[SD source and displays](sd.csv) compares the original 720×404p30 local MP4, the final 1280×720 display recording and the separate 720×480 display recording. Both screens showed labels 2,100 through 2,699 with every complete hold lasting two ticks. Both contained active audio and no measured timestamp gap. This short smoke test cannot qualify all SD material. Use `python -B sd.py GLYPHS.npz SOURCE.mp4 HD.mp4 SD.mp4 --out NEW.csv` from the parent directory. It checks the known source IDs before counting the original HDMI timestamps. The SD signal has a 720×360 active rectangle starting at row 60. Spatial resizing is for reading labels only.

[YouTube](youtube.json) compared the main control and final HD build in the same isolated profile. Both returned two local subscriptions. The anonymous search for Big Buck Bunny and standard 240p playback request both failed before playing. The clock evidence on newly written files read June 12, 2026 on a January 1, 2027 test host. The ordinary client returns generic preparation failures. Do not infer a particular HTTP or TLS status. An [earlier separate instrumented trial](../../stream/status.md) identified a sign-in requirement. No clock injection or account changes in this pass.
