# Offline HDMI alignment

Use Python 3.11 or later, NumPy and local FFmpeg on PATH. FFMPEG can override the executable. A local imageio-ffmpeg executable can also be selected with FFMPEG. Keep fusion.py and compare.py together. No live queries to the console are made.

Each input is a prefix pointing to a matching -capture.txt file containing the saved MP4 path on its last line. A reference also needs the corresponding .bin marker file. A direct path ending in .mp4 is accepted instead if its trace has the same stem. Take care to keep the actual capture and trace paired. Replace clean25 and clean24 below with the actual new clean capture names.

~~~powershell
python -B fusion.py --fps 25 --reference build/ceiling-lab/bankFusion25 build/ceiling-lab/clean25
python -B fusion.py --fps 24 --reference build/ceiling-lab/bankFusion24 build/ceiling-lab/clean24
~~~

The script defaults to evidence/fusion alongside itself. Pass --out to choose another output folder. Regenerate the instrumented checks with bankRing25 and bank25 instead of clean25, and bank24 instead of clean24. Each JSON includes the capture identity, measured times, fixed comparison windows and unresolved IDs. Each CSV lists visible picture onsets. Source indices start at zero. Source PTS advances by 512 ticks per frame in these two clips. The compressed feature caches use a prefix of the saved-file SHA-256. They are private scratch data and need no distribution.

## Counts and limits

The 25 fps input is Computerphile, video IAkj32VPcUE. The 24 fps input is Big Buck Bunny, video YE7VzlLtp-4. Results and thresholds are specific to these clips and this 60 Hz capture setup. The original captures are silent. No audio quality, specimen equivalence or network behavior can be inferred from this tool.

FFmpeg decodes the saved samples in timestamp order with no FPS conversion. The analysis uses area-filtered 192 by 108 luminance, rows 26 through 102 and columns 6 through 185. This excludes top-right notification fades. An onset needs at least three pixels to change by 16 levels. The early uniform 24 fps sky fade also accepts a mean brightness change above 0.6 levels in the first 260 samples. Consecutive observations of a held picture contribute only once. Small changes, static pictures, capture repeats and missing camera input remain hard to separate even if the saved timestamps have no gaps.

The instrumented reference checks that all draw PTS values are consecutive. It uses the first cut from black at ID 0 for Computerphile and the first post-sky cut at ID 285 for Big Buck Bunny. A monotone alignment associates independent image transitions with trace draw completion times, allowing skips on both sides. A fitted common offset absorbs the capture start and average scanout latency. Pairings more than 2.5 camera intervals away receive no credit. Absolute latency and exact presentation of unchanged images cannot be inferred. An unmatched ID is unresolved and is never filled in automatically.

Queries use an independent nearest-image search over all time-anchored reference pictures. No order prior is applied to the image search. A match needs mean squared luminance error at most 4 and a runner-up error at least 15 percent above the best. If the query also has a trace, its time alignment is used only as a cross-check. The 24 fps opening and slow fades can contain near-duplicates. Assess progression using the strong cut windows. Draw and image matches sometimes differ by a frame in ambiguous stretches. A long group at the tail can include unresolved motion and must not be described as a displayed freeze.

The progress rate divides the first-to-last source index difference by measured seconds. The visible rate instead uses the number of distinct identified pictures minus one. Samples at both endpoints are retained. The fixed windows are more comparable than averages over different recording lengths. Report the count of unresolved pictures alongside the rates. A momentary or startup rate slightly above the nominal cadence does not imply sustained playback.

## Instrumented checks

* bankFusion25 yielded 3,781 saved samples, with no saved timestamp gap beyond 25 ms. The first 585 visible pictures, IDs 0 through 584, ran at 24.975 fps. IDs 648 through 1216 gave 569 pictures at 21.624 fps. Across the longer capture, 1,392 IDs were observed from 0 through 1432. Most of the 41 unresolved pictures occurred around a static title. The progress rate was 23.495 fps and the visible rate was 22.822 fps.
* The independent bankRing25 recording matched all 549 consecutive reference pictures from 0 through 548. All 549 image matches agreed with its own trace. This short window measured 25.138 fps. It ends before the demanding section.
* bankFusion24 yielded 2,401 saved samples. A slow fade near the end prevents reliable identification of many pictures. Frames 72 through 213 gave 142 distinct appearances at 23.898 fps. The two hard cuts at 285 and 378 gave 94 at 22.410 fps. From 285 to 553 there were 257 observed IDs and 12 unresolved at a progress rate of 23.440 fps. In the shorter bank24 comparison six image matches differed from its own trace, concentrated in the opening and near-still sequence. All IDs 285 to 378 were resolved.

See [the original comparison](../bank25/README.md) for the separate earlier-session comparison against deep25. Its capture-wide tone difference makes a strict uncorrected image-only comparison unreliable. The two independent traces supported the attribution of visible image changes there.
