# Shorter disk seek preroll

**Hold for further testing.** Fewer queued samples at restart improve latency but also leave less time to absorb hard frames. The [ordinary image](../../release/ordinary.md) was already smooth in continuous playback. Keep that steady-state buffer.

## Mechanism

Use `python -B warm.py MEASURED_XboxMP4.cpp OUT.cpp` on an isolated measured stage. Link only the replacement player object with the same codec, audio, presentation and stream objects. The [candidate](warm.py) permits playback after a seek once 100 ms of audio and two post-target pictures are ready. It only affects asynchronous disk reads of 23–30 fps MPEG-4 Part 2 with at least twelve picture slots and an audio device of at least 32 kHz. It does not change the steady-state refill limit, drop pictures, speed the clock or relax decoder settings. A resume through the seek path is also eligible. A fresh start at zero is unaffected.

## Measured tradeoff

Regular 128 MiB Xbox, local Big Buck Bunny Q3. Compare request to first correct picture, then inspect the next 29 HDMI transitions in the unmodified master label sequence. These are upper bounds including the receiver. The first two columns use the ordinary and measured builds from the [Release series](../../release/images.csv). The final build is a diagnostic relink from Gate with the isolated player change. This difference in builds limits attribution.

| Seek | Ordinary ms | Measured ms | Short preroll ms | Nominal intervals in candidate |
| --- | ---: | ---: | ---: | ---: |
| 68% | 1,315 | 1,281 | 937 | 25 / 29 |
| 13% | 1,117 | 1,070 | 774 | 29 / 29 |
| 88% | 1,120 | 1,018 | 770 | 25 / 29 |
| 28% | 829 | 727 | 599 | 29 / 29 |

Each target produced all 30 picture IDs. Both baseline builds had 29/29 two-refresh holds for every seek, and the ordinary LAN comparison did too. The candidate improved all four seek latencies but made eight of 116 intervals uneven. At 88% four of these holds took a third blank. This is a regression in smooth recovery. [Action records](actions.csv) · [Exact labels and holds](holds.csv).

A separate matched Gate versus candidate seek to 91% with natural EOF improved the internal worker-to-first-draw time from 685 to 451 ms. Both retained all 570 timestamps in [586,605) with two refreshes apiece. Neither short test had mixer or device losses. This additional case would have missed the problem at 88%. [Title and trace hashes](tail/runs.csv) · [Timing](tail/windows.csv).

Repeat the two [interaction cycles](../interactive.md) per build. For each capture retain the generated labels and .actions. After onsets.py, run `python -B seek-holds.py NEW.csv LABEL_DIR,ACTIONS.csv`, adding more pairs as desired. Verify passthrough capture timestamps first. This checker requires an unambiguous target in the tested sequence and uninterrupted readings over the following second. For the separate tail case use a 3.5 s opening, seek to 91%, wait for EOF and collect the final trace. The displayed interval calculation ignores the requested seek gap. Mixer counters cover the whole trial.
