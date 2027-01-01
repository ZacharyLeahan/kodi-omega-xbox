# Absolute movie presentation slots

This is an isolated trial for the uSmooth fullscreen handoff. It supports the measured Copy and Ring diagnostic stages on 50 and 60 Hz XODK output. It does not change decoded pictures, the kernel, GPU interrupt service, wave buffers or link inputs.

## Method

1. Capture the hardware vblank counter when the playback clock starts. Choose an absolute target for each PTS from that epoch and the mode refresh. Use three slots of initial audio lead or one without audio. Three slots is an assumption for a device normally two to three 1024-sample blocks ahead. Confirm the lead independently on each device.
2. Prepare a picture starting two edges before the target. Suppress intermediate fullscreen redraws with a blank-count hint in the existing bounded idle wait. Input and seek processing keep running. The usual dialog and paused display paths remain active.
3. After releasing the player picture lock, defer SDL swap until the edge before the intended scan. The gate yields in one-millisecond sleeps and expires after 22 ms of elapsed steady-clock time. Oversleeps remain possible. Late submits go immediately. No intervening picture is thrown away.
4. Reconcile the display epoch with the master clock, never the draw completion time. A consistent two-slot error for 12 pictures adjusts the epoch by one blank. Rebase a large discontinuity and reset the clock on seeks, pause and teardown. Short late draws retain the original absolute schedule.

## Replay

```sh
g++ -std=c++17 -O2 -Wall -Wextra -Werror check.cpp -o check
./check
python3 sim.py "$LAB/copyP30.bin" "$LAB/copyP24.bin"
```

The C++ test exercises ten minutes of each nominal cadence, 32-bit vblank wrap, a four-slot stall, 59.94 and 60.06 Hz drift, seek/rebase and a disabled mode. The Python script uses the actual ordered PTS and per-frame CPU draw costs. A trace lacks GUI wake, source availability and post-draw GPU completion timestamps. The replay assumes a ready frame and varies those unmeasured wake and service costs. It is a conditional timing model.

| 720p trace | Actual cleanly timed intervals | 4 ms wake + 5 ms service model | 7 ms wake + 8 ms service model |
| --- | --- | --- | --- |
| 30 fps | 292 of 599 hold exactly twice | 599 of 599 | 579 of 599 |
| 24 fps | 407 of 479 hold two or three times | 479 of 479 | 477 of 479 |

The observed 24 fps count groups all double and triple holds, including cases out of phase. The test also reports exact 3/2 alternation separately. A simulated 75 ms scheduling delay produces a six-slot hold, then shorter intervals to recover the original schedule without discarding a picture.

## Trial integration

Run `python3 apply.py "$STAGE"` as a **second** transform after the existing observe stage. It edits only the two disposable files `xbmc/cores/XboxMP4.cpp` and `xbmc/windowing/xbox/WinSystemXboxGL.cpp`. The stage directory name must start with `stage`. Regenerate before trying a second variant. The script inlines the header to avoid invalidating unrelated objects in the lab cache. Both units compiled with the i686 Release flags for CopyMixApu and RingMixApuClip. The transform targets the lab only.

Compare matched files and binaries on the same output mode. Check PTS equality, duplicate/missing swaps, hold histograms, stereo source reads, APU events, CPU and pause/seek/stop. The measured PCRTC write is decisive. Serial gaps can also contain overlay redraws. Never infer success from only an average frame rate or from this replay.
