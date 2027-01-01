# Offline HDMI audit for unnumbered films

Use a finished Cam Link MP4 with its own soundtrack, passthrough timestamps and the complete 1280×720p60 picture. The reference must be the exact locally prepared 24 fps, 48 kHz AAC MP4. This matches the receiver recording against the file. No console, streaming, rendered frames or saved audio are needed.

Replace INPUTS, PRIVATE and OUTPUTS with local directories. Run from the Omega root in PowerShell with Python 3.11+, NumPy and PyAV. Windows runs below normal priority and decodes one thread at a time. Prefer analysing finished files between captures. Choose a fresh output folder for each command.

~~~powershell
python -B xbox/xodk/tests/playback/integration/films/test_audit.py
python -B xbox/xodk/tests/playback/integration/films/audit.py --library INPUTS S4 PRIVATE/fullNS4.mp4 --offset 850 --out OUTPUTS/replay-S4
python -B xbox/xodk/tests/playback/integration/films/audit.py --library INPUTS T3 PRIVATE/fullNT3.mp4 --offset 459 --out OUTPUTS/replay-T3
python -B xbox/xodk/tests/playback/integration/films/audit.py --library INPUTS T3 PRIVATE/fullNT3extra1.mp4 --offset 583 --out OUTPUTS/replay-T3b
python -B xbox/xodk/tests/playback/integration/films/audit.py --library INPUTS S3 PRIVATE/fullNS3extra1.mp4 --offset 850 --out OUTPUTS/replay-S3
~~~

S4 selects Sintel Q4. T3 selects Tears of Steel Q3. S3 is a negative control with known problems. Pass the folder containing the original MP4 files with `--library DIRECTORY`. The tool checks the exact SHA-256 of the reference and records the capture digest. --offset estimates source seconds at receiver time zero within roughly 9 s. Use 0 for a full recording started a few seconds before Play. Use a negative value for a longer lead-in. Analyse uninterrupted playback, splitting separate seeks or launches outside this tool. A recording that starts in a long silent opening has less measurable coverage.

## What the measurements support

* summary.json summarizes the independent picture and audio screens. Report receiver timestamps, coverage and discontinuities with every conclusion. The tool cannot certify every source picture or every sample of a movie.
* audio.csv evaluates 512 ms windows every half second after mono conversion to 8 kHz. The normalized correlation must reach 0.50 and beat the next match outside ±25 ms by 0.08. Initial search covers ±10 s, then ±2 s near the last sound match. The search widens after 2 s without a match. Receiver audio block timestamps are retained, including millisecond jitter. Windows containing a gap above 15 ms are excluded. Progress change compares the first and last groups of offsets over up to 10 s each. A negative result suggests sound lost time relative to capture. Check the full offset range and steps above 10 ms.
* The mute screen compares 16 ms windows every 4 ms inside stable clock brackets. It uses the quietest nearby reference over ±2 ms, requires at least −40 dBFS, compensates median gain and counts windows over 24 dB below that level. Overlapping flags form groups. A throwaway 21.33 ms mute tests sensitivity. Unmeasured, quiet or unstable intervals may still contain loss. A zero finding cannot establish zero mixer or device shortages.
* samples.csv contains one row per captured picture. The centered source crop is 1280×546 or 1280×572. Match normalized luma on a 40×28 grid to candidates within ±300 ms of the sound clock. Require both disjoint spatial subsets to agree, full correlation over 0.95, and a nearest rival with error above 1.35 times the best error plus 0.0002. No assumed 3:2 sequence guides selection. Low contrast, repeats, near ties, missing clock coverage and disagreements become blanks. Bracketing sound matches must be within 1.01 s of one another with at most 3.01 ms of offset change.
* holds.csv includes a run only when both boundaries identify sequential neighbors, all intervening samples agree, and every receiver timestamp increment is within 2 ms of 1/60 s. Alternation counts only touching pairs. Distinct candidates describe accepted source matches. Neither that count nor a run of two- and three-refresh holds proves completeness in ambiguous sections. A jump, long hold or reversal merits inspection, including capture health.
* Apparent picture lead compares a matched source onset and interpolated source audio at the first observed receiver sample of that picture. Positive means picture ahead. This includes receiver bias, timestamp phase and audio transport. It is neither calibrated lip sync nor directly comparable with the older sliding-window estimate.

## Checks on archived LAN excerpts

| Source and approximate offset | Sound matches | Receiver samples matched | Complete holds | Two / three / other | Alternating adjacent pairs | Video timestamp anomalies |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sintel Q4, 850 s | 49/49 | 1,440/1,501 | 575 | 288 / 287 / 0 | 574/574 | 0 |
| Tears Q3, 459 s | 48/49 | 1,231/1,501 | 487 | 244 / 243 / 0 | 485/485 | 0 |
| Tears Q3, 583 s | 48/49 | 1,250/1,501 | 452 | 227 / 225 / 0 | 431/431 | 0 |
| Sintel Q3, 850 s | 45/49 | 810/1,494 | 312 | 154 / 155 / 3 | 282/304 | 7 |

The first three excerpts had offset spans of 2.125, 2.125 and 1.25 ms, with zero deep mutes in 5,956, 5,427 and 5,787 active windows. The S3 offset span reached 490.5 ms with 17 steps above 10 ms. The mute screen excluded 2,875 windows there. Its zero flags do not outweigh those discontinuities. The three synthetic tests cover stationary or duplicated pictures, known alternating cadence, a five-refresh hold, an interrupted recording, a skipped candidate, silent and repeated audio, a clock step and a single mixer-period mute.

The correlation and mute tests adapt the Omega playback lab's GPL-2.0-or-later clockmatch.py and continuity.py. The film comparison extends the earlier meter/hdmi.py approach with individual match decisions and preserved timing. Film sources and attribution are documented in [the movie credits](../../movies/CREDITS.txt). No movie data is bundled.
