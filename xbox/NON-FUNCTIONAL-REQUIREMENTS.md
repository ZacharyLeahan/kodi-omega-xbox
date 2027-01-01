# Playback acceptance on the original Xbox

These are the working gates for the experimental engine, derived from [issue 114](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/114). They apply to a **specific build, input and transport**. Existing [trial criteria](xodk/tests/playback/movies/criteria.md) remain fixed for the original experiment. They can screen candidates. Passing a diagnostic screen alone leaves release qualification open.

## Current integration evidence

The [private Beta 2 evaluation](BETA2-CANDIDATE.md) follows the integration below. Its A/V control is relative, one local seek remained over a second and the endurance test contained a real pause. A single clean run does not close [issue 114](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/114). For headline results aim for three complete runs per identical build, input and topology. Keep all outcomes. Record both network endpoints, frame-rate rational, rolling 100 ms, 1 s and GOP peaks, clock calibration, unscored intervals and counter overhead. Seek independent replication separately. Follow the [overnight policy](HARDWARE-QUEUE.md).

The [complete clean comparison](xodk/tests/playback/integration/results/README.md) passes the numbered picture, full-run speed and cadence tests on the specified wired HTTP Q5 file. Its sound check covers matched active windows and excludes silence and uncertain alignments. The [separate counter run](xodk/tests/playback/lan/combined/full/README.md) includes mixer, APU and CPU data. Absolute calibrated A/V delay, visual quality across features and long-form reliability need additional evidence. Keep these gates open until verified.

The [final candidate](PLAYBACK-RELEASE.md) repeated full Q5 over HTTP and full Q3 on disk. Eight seeks landed within 28 ms of target and continued. Three of four disk seeks exceeded one second. The apparent uncalibrated Q5 picture lead reached 59.17 ms. A separate post-transfer network outage required exiting the title. Retain these exceptions when evaluating the picture pass. The two cropped 24 fps movies support a motion-sample claim only.

## Release decision

Use the same 733 MHz physical console and RAM configuration, display, source checksum, audio tracks, decoder profile, filtering and delivery method. Document any difference. A source is its compressed resolution and rate. An output is the display mode. A 720p60 output can show 480p video. Treat a 64 MiB guest and a 128 MiB physical Xbox as different targets.

| Gate | Measurement and decision |
| --- | --- |
| Sound | No missing mixer samples, short reads, read errors, APU underruns or drops in steady playback. Listen to HDMI with actual sound, including the opening, difficult scenes, seek recovery and final drain. Silence inserted by a mixer can mask a device underrun. Report empty queue observations separately. |
| Speed | Elapsed scanout span is refresh count divided by measured refresh Hz. Divide the media span between the same two pictures by that time. Require 0.999–1.001× over the complete run. Include wall duration and slowest rolling windows to detect a later catch-up. |
| Synchronization | Absolute calibrated output error at most 50 ms including sustained drift. Positive means the picture leads the sound. Report start, end and worst credible excursions. Use a known simultaneous audio/visual marker, measure capture bias independently and reject timestamps crossing capture gaps. The APU-adjusted p95 estimate above 60 ms fails triage. A lower estimate cannot certify physical sync. |
| Delivery | For these deterministic fixtures require every picture once in sequence, with no dropped reconstruction, decoder discard, reduced dimensions or overwritten receipts. Also report delivery percent against the issue's 99.9% proposal. Count intentional omissions as losses. Draws, swapped buffers and refreshes are three different quantities. |
| Pacing | On the 60 Hz rig at least 95% of intervals must have the expected length. No hold of 100 ms or more. Record median, p95, p99, worst, phase and recurring hitches. For integral 24 fps, three and two blanks should alternate. At 30 fps require two. For 24000/1001 or another rate, compute each expected slot by rounding cumulative PTS at measured refresh and allow cadence phase to advance. The supplied automated movie scorer only covers 24/30 integral. |
| Picture | Compare to the same cropped, resized master, target mean VMAF ≥90, and review motion, cuts, grain, subtitles, shadows, highlights and ringing. Include SSIM and PSNR where VMAF saturates. A sample of source-compression quality cannot validate decoded reference surfaces. Label Fast filtering separately from Normal. |
| Resources | Target ≤90% mean CPU and inspect peak pressure with audio running. Record minimum available RAM, memory before and after each open, worker, surface and handle recovery. Reject repeatable progressive loss or failed allocations. Sampled minima can miss shorter spikes. No universal RAM floor is inferred. |
| Interaction | Measure from Play or Seek request to first correct visible picture, independently of acknowledgment latency. Seek both ways, confirm timestamps and subsequent progress. Require local seek under one second. Report LAN and native YouTube separately. Verify repeated pause, resume, Stop, EOF and transition to another title. |
| Reliability | Complete the movie, return to the UI and launch another title. Also run a feature-length soak. A ten-minute short does not establish two-hour stability. Recheck controller response, dashboard return and normal settings. |

Release requires a clean regular-kernel XBE without the observer, sampler or continuous network polling. Pair a counter build with an independently captured ordinary build. Store executable and media digests, relevant source commit, toolchain and flags. Keep the original video, packets, credentials, dumps and machine-specific details outside Git. If exactly identical packets cannot be recovered from an online service, only the controlled RAM replay can claim byte-matched decode. Confirm live behaviour separately.

## Physical procedure

1. Use an isolated application and test profile. Confirm the binary identity and [HTTP ABI](xodk/tests/playback/lifecycle/HTTP-ABI.md). Keep the installed dashboard and software environment intact. Check controller input through the Windows companion and direct S3. Confirm a fresh Cam Link frame and its paired digital audio source.
2. Run a numbered local control with a known sound event. Cross-check [scanout receipts](xodk/tests/playback/meter/README.md) with HDMI samples, refresh spacing, decoded audio block timestamps and capture discontinuities. Compare measured and ordinary builds in alternating order. Run OXOS only for attribution. No-debugger OXOS is its own control.
3. Test a short local seek, Stop, EOF and re-open before longer or network runs. If both the controller completions and network stop, preserve the last evidence and stop that experiment. Do not rerun a known incoherent build.
4. Run each [open movie](xodk/tests/playback/movies/README.md) untouched from zero. Repeat identical bytes over LAN. Prefer rolling one-, five- and twenty-second windows, including the bitrate peak. Test actual seeks in separate trials. A streaming source needs first-picture, buffering, forward/backward seek, recovery and repeated-launch observations of its own.
5. Run the ordinary release at the same settings, compare the same intervals and inspect the output. Record missing observations as unverified, even if the RPC returned success. Verify the original dashboard after the lab run.

## Automated comparison

From `xbox/xodk/tests/playback/movies` run the following with Python 3.11 or newer.

~~~sh
python -B test-grade.py
python -B test-accept.py
python -B audit.py
python -B accept.py .
python -B accept.py TRIAL --control CONTROL
~~~

[accept.py](xodk/tests/playback/movies/accept.py) reads movies.csv from each directory. Include at most one run per route per invocation. Each directory can supply observations.json, a mapping from the diagnostic trace digest to independent evidence. [The synthetic cases](xodk/tests/playback/movies/test-accept.py) give the exact fields and check good, failing, incomplete, unmatched and repeated observations. The sidecar may never replace trace values.

Supply the rig label, RAM in MiB, kernel, output, codec, audio and filter to establish comparability. The separate `clean_xbe` identifies the ordinary binary. `timed_digest` is the digest of its timing evidence. Record the true/false observations from the physical procedure only after verification. `visible_seek_ms` and `worst_abs_av_ms` are nonnegative measurements. A declared pass still requires review of the underlying evidence. An automated reader cannot assess lip movement or hear damaged dialogue. The comparator flags a one-refresh increase in p95, p99 or worst hold, 3 percentage points of CPU, one point of cadence, 2 MiB of RAM or 250 ms in first scan for repetition. These are investigation triggers chosen for this bench. Missing or unmatched baselines cannot certify an improvement.

Exit codes are 0 for complete passing observations, 1 for a measured failure and 2 for incomplete verification. A measured failure takes precedence over missing data. Never turn a missing trace into zeros.

## Baselines by evidence type

* [Physical movies](xodk/tests/playback/movies/movies.csv) carry the XBE, source, scanout and sound measurements. The local Q3 Big Buck Bunny run passed the original diagnostic criteria. The corresponding LAN run failed speed and mixer continuity. Neither is final Release acceptance.
* [Native streams](xodk/tests/playback/film/STREAMS.md) and [matched packet trials](xodk/tests/playback/p3/assembly/README.md) distinguish opening handoffs from sustained display and decoder-only rates. A fast opening does not cover a difficult interval.
* The [guest study](xodk/tests/playback/limited/README.md) identifies memory pressure and lifecycle risks. It does not measure physical Pentium III speed. The [ledger](VIDEO-OPTIMIZATION-LEDGER.md) explains how sampling changes the result.
