# Real movie scenes on Xbox

> Historical private-disc measurements only. Do not distribute personal media or recordings. Use the [approved open masters](../../../../OPEN-MOVIES.md) for all new comparisons and demos.

December 31, 2026. The target is the original Xbox with 128 MiB and an unmodified CPU clock. These results describe the local Omega experiment, including the timed presentation changes. The [encoding guide](../../../../BLURAY-ENCODING.md) discusses practical limits for full features.

## Matched movie runs

Each row contains local Xbox disk / HTTP LAN results from the same video bytes. Empty means audio queue starvation transitions. FPS counts successful **distinct** draws at the player, before HDMI. See the capture checks below for independent evidence. VMAF is measured separately from the source.

| Film and encode | VMAF | Average / peak video Mb/s | Wall ms | FPS | CPU % | Low free MiB | Empty | Longest interval ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parasite baseline21 | 95.27 | 2.46 / 6.86 | 90340 / 90582 | 23.888 / 23.824 | 86.9 / 80.7 | 35.5 / 31.7 | 46 / 95 | 174 / 264 |
| Babygirl baseline21 | 91.90 | 5.44 / 13.74 | 106083 / 110147 | 20.343 / 19.592 | 92.6 / 92.7 | 33.0 / 30.3 | 1150 / 1199 | 203 / 496 |
| Parasite baseline18 | 97.07 | 3.95 / 10.20 | 91930 / 94274 | 23.474 / 22.891 | 87.0 / 88.5 | 34.8 / 31.8 | 302 / 429 | 160 / 471 |
| Babygirl baseline18 | 94.89 | 11.80 / 22.44 | 131346 / 137663 | 16.430 / 15.676 | 96.9 / 96.5 | 30.1 / 32.6 | 1821 / 1866 | 417 / 700 |
| Parasite part2 q5 | 93.17 | 2.13 / 5.52 | 90012 / 90010 | 23.975 / 23.975 | 51.7 / 53.4 | 32.7 / 28.2 | 0 / 0 | 81 / 85 |
| Babygirl part2 q5 | 87.99 | 3.05 / 8.26 | 90007 / 90006 | 23.976 / 23.976 | 63.2 / 65.2 | 31.2 / 29.9 | 0 / 0 | 83 / 91 |
| Babygirl part2 q3 1280 | 93.12 | 7.02 / 18.34 | 89995 / 94301 | 23.979 / 22.884 | 74.3 / 75.3 | 30.4 / 25.1 | 0 / 141 | 124 / 1439 |
| Parasite part2 q3 1280 | 96.45 | 3.70 / 10.28 | 90011 / 90000 | 23.975 / 23.978 | 55.4 / 58.1 | 31.6 / 30.0 | 0 / 0 | 93 / 79 |
| Babygirl part2 q2 1280 | 95.07 | 14.55 / 32.36 | 93975 / - | 22.964 / - | 87.9 / - | 31.3 / - | 464 / - | 347 / - |
| Parasite part2 q2 1280 | 97.45 | 6.12 / 17.15 | 90011 / 90004 | 23.975 / 23.977 | 61.9 / 66.0 | 30.7 / 28.5 | 0 / 0 | 83 / 189 |
| Babygirl part2 q4 1280 | 90.09 | 4.41 / 12.02 | - / 89994 | - / 23.979 | - / 70.1 | - / 21.2 | - / 0 | - / 135 |

The [quality measurements](quality.csv) include luma SSIM, PSNR, 5th-percentile VMAF and the worst 24-frame window. Peak bitrate uses a sliding 24-frame window. A dash indicates an untested transport.

## Measurement method

All six supplied files are 90.05-second MP4s with 2,158 unmarked frames at 24000/1001 fps. The first video timestamp is 1001 on a 24,000 Hz clock. The tests start at 01:46:10 in *Parasite* and 00:29:00 in *Babygirl*. All three variants of each title carry identical compressed AAC audio. Every local copy was read back and compared to the original. LAN means HTTP byte ranges from those same files on the local network. The host served existing bytes without decoding or transcoding.

These are runs on the 128 MiB console using a separate Omega profile, XODK 0.1.16-BETA and the normal kernel. HDMI is 1280x720 at 60 Hz. The two active picture sizes are 1280x536 and 1280x640. A 1280x720 frame has 3600 macroblocks, compared to 2720 and 3200 respectively. All comparisons use the same presentation and queue changes from the preceding [ceiling trials](../../../../VIDEO-CEILING.md). Neither the installed dashboard nor the original media was used as an output directory.

* The instrumented Release player stores video PTS and monotonic milliseconds for each successful new planar draw. The record is written at EOF. Empty events count transitions to an empty audio queue before the last sample, excluding intentional drain. They are a starvation signal, not a measurement of audible gap duration. CPU is one minus idle time divided by elapsed kernel time. RAM is the lowest sampled free memory, in MiB. Startup and prebuffer are outside the wall time. Video and audio decoder timers include preemption and startup.
* Frame rate is unique presentation timestamps divided by playback wall time. The maximum hold is the longest interval between successive new draws. The movie runs have no continuous remote polling. The controller issued Play, checked at the end of the expected window, and waited longer for slow files. A 96-second recording can end before a slow run finishes. The Xbox continued to EOF.
* The Windows companion recorded Cam Link. The four original CRF 21 runs used the HDMI splitter. The remaining tests used a direct connection. Captures are silent. Camera sample counts and spacing are from the saved video stream. Two captures (tN5 and xlabL9) started late and needed a wider offset search. The output of a draw can still be lost before scanout.
* For unmarked footage, [match_capture.py](match_capture.py) estimates a start offset and local drift between the event clock and the camera. It compares 160x80 luma signatures against nearby source frames. It requires low normalized error and separation from the runner-up. Repeats, very dark or still pictures, overlays and compression can confuse the estimate. A missing match does not by itself establish a skipped frame. The stronger column uses more than 10% separation. The two estimates are diagnostics, not statistical confidence bounds.
* Matched objective scores compare encoded pictures with the corresponding cropped, Lanczos-resized disc source in limited-range BT.709 sample space. They cover all 2,158 frames of each title. *Parasite* uses only the upper 402 of 536 active rows to exclude subtitle timing differences. *Babygirl* uses the full 640 rows. Smaller versions are upscaled for comparison to the same 1280-wide reference. Compare scores within a film. VMAF and luma SSIM cannot describe color-matrix errors, lost detail relative to the full disc, audio gaps or uneven motion.
* The untagged Part 2 trials need special care. The current renderer falls back to BT.601 for unspecified matrices. The new Q4 and Q3 MP4 candidates use explicit limited-range BT.709 color metadata verified in host decoder output. Freshly rendered subtitle cues on the additional *Parasite* encodes differ near some boundaries. They use the original disc pictures, keep the same video packet times and copy the benchmark AAC packets.

The [film data](films.csv), [capture checks](hdmi.csv) and [draw timestamps](ticks.csv) contain only measurements and file identities. Use Python 3, NumPy and FFmpeg with the matching private inputs to repeat a comparison.

~~~sh
python match_capture.py Parasite-part2-q5.mp4 recording.mp4 ticks.csv tL3 536
~~~

## What held up on a repeat

The direct HDMI controls repeated both CRF 21 scenes after a regular-kernel reboot. The *Parasite* local repeat finished in 90.004 s with no audio starvation. Its earlier 46 empty events and the LAN repeat's 69 make this a marginal setting. *Babygirl* took 106.854 s locally and 110.815 s over LAN in the repeats, very close to the original 106.083 and 110.147. The wiring change was accompanied by a reboot, changed cache state and a new run order. These measurements cannot isolate a splitter effect.

On the two original MPEG-4 Q5 clips all four runs ended with 2,158 discrete successful draws, no audio starvation, no frame discards and 89.99 to 90.02 s of playback. Q3 on *Babygirl* had 141 audio gaps over LAN but none from disk. Starting with a 10 MiB compressed reserve in a 12 MiB ring reduced this to 21, after a 1.006 s wait. A 16 MiB reserve in an 18 MiB ring with larger reads took 1.780 s and gave 24. Those experiments left 17.23 and 12.41 MiB free. They did not justify the memory cost. The plain completed requests delivered all requested bytes. This is evidence of latency or scheduling pressure despite complete transfers, not an identified SDK disconnect. No upstream issue is inferred. The most pronounced repeated stalls were near 6.84 and 9.38 seconds. The first reserve reported only 196 ms of total waiting inside the empty-ring condition, which does not explain the entire presentation deficit.

### Clean Release on the normal kernel

The test directory's default executable had SHA-256 feabc72100c54aba165e1a39d4af04b780e7908a82626f3c989bc3e441c9c7fa. The clean run used no profiling, stream progress logging, continuous MCP queries or synthetic film markers. Each movie returned to idle by the completion check. Capture alignment uses nominal film time without an Xbox event file. The camera intervals below span the first and last accepted matches, not the exact decoder start or endpoint.

| Clean run | Distinct nearest matches / 2158 | Stricter matches | Camera interval | Saved samples |
| --- | ---: | ---: | ---: | ---: |
| xcleanL9, Parasite Q2 local | 2142 | 2089 | 89.90 s | 5761 |
| xcleanL8, Babygirl Q3 local | 2093 | 1941 | 89.93 s | 5761 |
| xcleanN6, Babygirl Q4 LAN | 2096 | 1946 | 89.90 s | 5761 |

The clean runs cannot supply audio queue counts. Event records in the instrumented build and visual matches on the clean build are complementary checks. A separate 60% seek on the 90.05 s *Babygirl* Q4 LAN clip requested about 54.03 s, opened an HTTP range starting at byte 33,822,423 and showed 59.233 s at the six-second follow-up. This confirms forward playback in the intended region without measuring the exact first picture after seeking.

Two instrumented recordings (tN5 and xlabL9) reported camera-side buffer drops and needed a wider start-offset search. xlabL9 saved 5,756 samples with a 50 ms maximum spacing, while its clean repeat saved 5,761. For the clean checks the camera is the only visual timing evidence. A long interval or zero audio gaps alone cannot guarantee flawless motion.


## Replay notes

Use the [previous playback setup](../README.md) through uSmooth, with 128 MiB and 720p HDMI. Keep a clean uSmooth executable. For timed runs apply [film-counters.patch](film-counters.patch) to that clean source stage. The 5,000-event array is sized for short tests. The code stores consecutive little-endian pairs of 32-bit video PTS and tick milliseconds at Q:/film-events.bin. Read this file after each local or LAN movie ends, before another movie can replace it. Subtract the matching startms value using unsigned wraparound. The source frames for these fixtures are pts/1001 - 1. Do not reuse this conversion for other time bases. Confirm the count agrees with the events field. The counter deliberately stays off during clean capture.

The [reference-plane patch](reference-planes.patch) is an independent opt-in trial against the clean stage. For comparable timings, use the seven-register, neighbor-cache and weighted build. The larger LAN reserves did not pass. They are documented here without changing the network implementation. Use the [YouTube results](STREAMS.md) for the stream experiments and console profile.
