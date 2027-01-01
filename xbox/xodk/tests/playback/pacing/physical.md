# Physical presentation timing

On the regular kernel, scheduling a movie against absolute vertical blanks improved cadence. The renderer occasionally woke after its intended edge. In the first 30 fps control, 54 of 62 late pictures were first seen at the third blank after the draw measurement. Their mean draw elapsed time was 5.72 ms, against 1.67 ms on the intended edge. This includes CPU scheduling and fallback work. A late display time alone cannot identify a GPU fault.

[apply.py](apply.py) and [Cadence.h](Cadence.h) are the display transform. Follow the [model and test](README.md). The same two source anchors work without the display or audio probes. [prio.py](prio.py) then sets only the single-use HD movie decoder thread to below normal for file inputs. Leave the GUI, network and mixer priorities alone. It never changes the installed dashboard, SDK or firmware. This opt-in is specific to the current per-movie worker. Reevaluate the lifetime if workers become persistent.

## Registered observations

[The run table](pacing.csv) records the XBE and trace identities. Every row used 720p output. The 20 second controls use numbered local 1280x720 MPEG-4 Part 2 fixtures with audio. The movie stress interval contains 1,697 timestamps, from 578 s to end of Big Buck Bunny Q3, after a 91 percent seek. Source 30 fps requires two refresh intervals per picture. For 24 fps, correct_length accepts two or three blanks. correct_phase also checks the specific alternating 3/2 sequence. CPU is between first and last draw counters. Mixer, memory and APU-adjusted estimates cover the trial, including startup and the seek. The offset is relative to the playback clock adjusted for sampled device lead, with uncertainty from refresh phase and device reporting. The mixer's excluded tail does not prove sound reached HDMI.

| 60 Hz test | Prior timing | Absolute slots | Also yield CPU to rendering |
| --- | ---: | ---: | ---: |
| 30 fps control, correct phase | 263/599 | 494/599 | 599/599 |
| 24 fps control, correct phase | 221/479 | 452/479 | 479/479 |
| Q3 local tail, correct phase | 654/1696 | 1335/1696 | 1696/1696 |
| Q3 local tail, CPU | 76.76% | 75.07% | 76.51% |

The first column of the short controls comes from earlier builds. The 24 fps row used the upload path and 30 fps used the original ring build. They give context only. The three local movie rows use the same signed coefficient table, motion code and aligned disk worker with and without the two timing changes. Absolute slots alone reached 30.000 fps overall. The priority change removed the remaining single-blank and triple-blank holds in this test. The hard [586,605) interval still reached 99.55 percent busy.

LAN did not meet the same standard. The combined version delivered 28.35 fps over the visible tail, only 25.59 fps over the hard section and missed 3.31 s of mixer audio. Network and disk use the same source bytes and timings. The faster display path cannot substitute for sufficient decoder and transport headroom. Neither control certifies a complete movie.
