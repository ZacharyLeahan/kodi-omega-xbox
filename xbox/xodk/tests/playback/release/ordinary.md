# Complete clean Release playback over HDMI

**Result.** The ordinary 128 MiB Release image at `c69260c1` reached natural idle after one complete local Q3 Big Buck Bunny playback with no counter or selector hooks. The independent Cam Link reading identified every expected picture at 1280×720, 30 fps. All eight requested seeks across four subsequent launches landed correctly. Three out of four disk seek measurements exceed the one-second user-visible target. Absolute A/V calibration also remains open.

Use [the isolated build recipe](README.md) at `9dd70f663995` and match [the ordinary image](images.csv). This is the experimental engine in a clean Release build. The installed dashboard did not change. Use the Q3 source SHA-256 starting `50059822`, 48 kHz stereo AAC, the original Xbox with the regular kernel and 720p60 output, and no polling during playback. Record the entire HDMI interval from before Open through the end, including audio from the paired Cam Link endpoint. The Windows companion used passthrough video timestamps with the audio buffer set to 20 ms. No OXOS, profile counters or direct Xbox picture measurements were active. Keep captures and private settings outside Git.

## End-to-end results

* [All visible labels](ordinary-picture.csv). Of 39,361 receiver samples, 38,092 were inside the film and all were readable. All 19,037 distinct picture labels appeared in order, starting at 0 and ending at 19,036. The conservative interior comparison excludes the first and last holds. All 19,035 remaining intervals lasted two refreshes. Median, p95, p99 and worst were 33.333 ms. No HDMI timestamp gap. No source rescaling or frame-skip mode.
* [Audio clock](ordinary-clock.csv). Of 1,269 possible matches, 1,242 sound windows passed the independent correlation and uniqueness checks. First and last matched source times were 0.400 s and 633.867 s. The longest unmeasured span was 2.5 s. The relative sound progress changed 17 ms between the start and end groups of matches. Median apparent picture lead was 49.69 ms, p95 56.8 ms. These include the device and receiver. They cannot certify the calibrated 50 ms requirement.
* [Dropout screen](ordinary-sound.csv). No deep mute appeared in 112,353 comparable overlapping windows. There were 42,722 quiet windows and 8,849 outside the measured region or without adequate clock agreement. This screen cannot detect every click, inserted sample, missing channel or end trim. The ordinary binary has no mixer counters. Do not substitute this for listening and calibrated sync.
* The Play acknowledgment took 103.4 ms. Free memory before and after the entire movie was 64,028,672 and 64,360,448 bytes. No periodic memory query ran during the movie.

## Independent controls and seeks

[Activity measurements](ordinary-actions.csv) use the [host request protocol](../labels/interactive.md) and the same clean image. The two local opens became visible after 831 and 784 ms. The two LAN opens took 919 and 960 ms. All eight seeks reached their target within 28 ms of source time and advanced afterwards. Local observed latencies were 1,315, 1,117, 1,120 and 829 ms. LAN latencies were 1,666, 1,347, 1,505 and 953 ms. These include receiver delay. Four pauses held, four resumes advanced within 120 ms, and four physical S3 B presses ended in idle. The host Stop time includes companion startup and controller release. It is not decoder teardown time.

Free memory after the two local cycles was 63,823,872 and 62,971,904 bytes. After the LAN cycles it was 63,029,248 and 62,832,640 bytes. A small net difference over four cycles cannot distinguish cache warm-up from retention. A longer soak with handle counts remains necessary.

## Reproduction

Use the [picture reader](../labels/README.md), [sound matcher](../labels/clock.md) and [interaction protocol](../labels/interactive.md). From the labels folder run `python -B continuity.py SOURCE.mp4 CLOCK_RESULTS RECORDING.mp4 --out NEW.csv`. Python 3.11+, NumPy, PyAV and FFmpeg are required. CLOCK_RESULTS must contain the detailed clockmatch output from the same capture.

The sound screen aligns 16 ms windows every 4 ms against matched reference times, excluding brackets wider than 1.01 s, offset jumps over 3 ms and timing gaps. It checks only audio above −40 dBFS RMS throughout a ±2 ms neighborhood. It estimates the ordinary gain, then flags power more than 24 dB below the quietest nearby reference relative to that gain. An in-memory 1,024-sample-at-48-kHz mute in an active interval must be detected. No audio is exported. This is a targeted negative check, with no guarantee for unmeasured intervals.

## Independent cost of the counters

Repeated the full disk run with `b35eaf08`, the separate measured build at the same revision. OXOS was off in both. [Video observations](meter-picture.csv) · [Audio matches](meter-clock.csv) · [Mute screen](meter-sound.csv) · [Internal counts](meter/runs.csv) · [Intervals](meter/windows.csv).

| Physical result | Ordinary | Measured |
| --- | ---: | ---: |
| Available bytes before Open | 64,028,672 | 62,705,664 |
| Available bytes after EOF | 64,360,448 | 62,963,712 |
| Cam Link distinct labels | 19,037 | 19,037 |
| Complete interior holds at two blanks | 19,035 / 19,035 | 19,035 / 19,035 |
| HDMI frame rate | 30.0001 | 30.0001 |
| Sound matches of 1,269 | 1,242 | 1,243 |
| Change in sound progress, ms | 17.00 | 16.75 |
| Apparent picture lead p50 / p95, ms | 49.69 / 56.80 | 44.26 / 50.44 |

All 19,035 measured interior holds agreed with the corresponding GPU receipt differences. The ordinary and measured preloaded image sizes differ by 1,392,640 bytes. The two pre-playback free memory samples differ by 1,323,008 bytes. No effect on observed cadence at this ceiling. This pair does not establish zero CPU overhead. It cannot resolve spare CPU under a playback cap. The measured image recorded 73.00% CPU busy, minimum 24.12 MiB free, and zero missed samples in 30,438,400 checked frames of mixer output. No deep mute in 112,953 comparable windows. No device or queue warnings.

For [takes.py](../meter/takes.py) supply a new directory and one or more `ARM,CODE,IMAGE.xbe,TRACE.bin` arguments. Verify deployment separately. The script computes both hashes, reports totals for each file and emits only covered source intervals. `shown` uses the first and last visible PTS. It is omitted for seeks. Interval speed and holds use a nominal 60 Hz on these captures and the tool also reports measured refresh. Empty queues and mixer totals are for each whole session. The conventional 2/3 blank length count alone does not verify phase at 25 fps.
