# Independent HDMI timing check

The Windows companion captured 720p60 on Cam Link with its paired digital HDMI audio endpoint on the same DirectShow graph. No microphone, desktop loopback, system mixer change or external media service was involved. These are recordings of a physical Xbox. See [the eight recording hashes and measured windows](calibration-av.csv). Recordings are private lab artifacts and are excluded from the repository.

The player clock, the APU queue estimate and the capture clock are distinct. All of these observations used the Q3 Big Buck Bunny input. The credits belong to Blender Foundation and the Sunflower contributors. See [the supplied movie attribution](../movies/CREDITS.txt).

## Why audio blocks need timestamps

Earlier code took the time of the first resampled block and treated the following raw PCM bytes as contiguous in time. The default Windows capture had a 230 ms timestamp gap near the first half second. The old method consequently reported a video lag of 172 ms on a clip where changing the capture buffer to 20 ms suggested a lead of 56 ms. Attribution to the player would have been incorrect.

[hdmi.py](hdmi.py) now reads each decoded audio block's timestamp and length and excludes windows across capture discontinuities greater than 15 ms. It records those discontinuities separately. [hdmi-check.py](hdmi-check.py) uses synthetic arrays in memory to test continuous audio and known gaps of 228, 230 and 216 ms. Run with Python and NumPy. Correlation checks require FFmpeg and a recording with audio.

* Both 20 ms buffer attempts showed a 56 ms apparent video lead. One used the default video timestamps, the other used the host clock. The 100 ms buffer and initial default capture also gave 56 ms after the fix. The 5 ms trial had a mid-capture discontinuity and returned 52 ms. Keep 20 ms for the following recordings and check for gaps every time.
* The earlier baseline recording lost 406 ms of relative audio progress across the scene near 318 s. The same part of the film on the optimized player had a 2.1 ms maximum spread. The nearby action recording at 417 s had 1,501 captured video frames, no gap reported in the audio capture, 47 matched audio windows, a 2.1 ms spread and a 56 ms apparent lead.
* Video lead is the best matching offset in moving luma windows at 4 ms search increments. Plateaus, source cadence and refresh phase limit precision. Apparent lead includes any fixed delay in the Xbox output chain, HDMI adapter, capture device, driver and host timestamps. A stable difference between clocks demonstrates continuity. The absolute output offset has no independent physical calibration here. Do not subtract 56 ms from the player clock.

The action and credit clips were resized and encoded for the Xbox from the user's test media, then recorded at the Xbox's output mode. Big Buck Bunny has a donor-source label in its picture. The presented input is 1280x720, regardless of that label.
