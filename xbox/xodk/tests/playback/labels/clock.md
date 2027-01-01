# Measuring soundtrack progress against printed picture numbers

[First validate the frame reader](README.md). Compare **observed HDMI picture onsets** with sound matched to the corresponding prepared movie. This is an external measurement and needs no instrumented player. Use the same encode as the capture. The allowed movie hashes come from [the input list](../vlc/inputs.csv). A file with the wrong quantizer can have the same audio. Verify the caller's source identity independently.

~~~sh
python -B test-clockmatch.py
python -B clockmatch.py Q3.mp4 labels control.mp4 ordinary.mp4 --out sound
~~~

Generate labels as described in the parent procedure. Use NumPy, FFmpeg and PyAV. Preserve the exact timestamps as captured. The matcher accepts neither an assumed camera rate nor a constant correction for device latency. [Host tests](test-clockmatch.py) include positive and negative delay to 1.2 s, a slowly moving offset, DC and gain changes, silent and repeated inputs, a maximum at the search boundary and a 230 ms timestamp discontinuity.

Every half second, compare 4,096 samples of recorded sound at 8 kHz with the reference in a two-second radius around a visible picture number. The radius avoids a previously observed false match to a similar sound 16 s away. The audio registration still searches independently within that interval. It cannot diagnose an absolute offset outside the search range. Ignore silent blocks, peaks at the search boundary, and blocks straddling timestamp gaps above 15 ms. Require normalized correlation of at least 0.50 and a margin of 0.08 over competitors beyond 25 ms. A visibly changing picture number with no match proves nothing about sound. Inspect unresolved rows in the private per-window CSV.

* **Lead** is video media time less matched sound media time at the observed first sample of that picture. Use the nearest onset within 50 ms of the window center, excluding the first possibly cut label. Report percentiles over matched blocks. Display sampling, scheduling, audio delay, capture bias and position within an irregular hold limit the absolute accuracy. It measures the combined receiver path.
* **Sound progress change** compares source minus capture offsets at the two ends. Use medians over the first and last quarters of the matched source span, capped at ten seconds each. A negative value means sound lost ground against elapsed time. Picture and soundtrack can slow together while the lead stays small. The estimate excludes unmatched ends. Do not infer a glitch-free movie, or application mixer starvation, solely from these numbers.

## Controls on the measured Xbox build

[Five independently labeled excerpts](clocks.csv). Across 143 matched local windows, the three median apparent leads are 54.46 to 55.31 ms. The 312 s sample had a gap. Its crossing window was rejected. The action and late credits had no detected capture sound gaps. The two local matched progress changes there are +0.12 and +1.12 ms. The LAN action excerpt lost about 363 ms between its endpoint medians, in line with the longer holds seen by [the picture counter](README.md). The LAN credits matched in just 19 windows out of 49 with a 7.533 s unmeasured stretch. Its endpoint change alone cannot establish the precise timing of individual glitches. Use the [full film's mixer count](../movies/movies.csv) for sample loss. No capture, samples or generated glyphs are part of this kit.
