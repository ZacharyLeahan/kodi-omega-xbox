# Open movies for Xbox playback tests

Use public-domain or openly licensed movies for benchmarks, documentation, release demos and upstream evidence. Our three reference films use [Creative Commons Attribution 3.0](https://creativecommons.org/licenses/by/3.0/). The filmmakers retain copyright. Credit them whenever you share footage.

| Reference film | Tested picture | What it tests |
| --- | --- | --- |
| Big Buck Bunny, Sunflower edition | 1280×720 at 30 fps | Full-height HD, high motion and the demanding ending over wired HTTP |
| Sintel | 1280×546 at 24 fps | Film cadence, cropped widescreen playback and audio continuity through the credits |
| Tears of Steel | 1280×572 at 24 fps | Live action with visual effects and dialogue |

Use the numbered Sunflower edition of Big Buck Bunny for routine decoder work, bitrate variants, endurance, Redux and the [Playback Atlas](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/120). Keep the [exact Q5 file](xodk/tests/playback/movies/verified.csv) fixed. Change one encoding variable at a time from the master. Reserve Sintel and Tears of Steel for release compatibility or a specific regression. Follow the [hardware schedule](HARDWARE-QUEUE.md).

Keep earlier private-disc measurements labeled as historical context. Use open inputs for new comparisons.

## Credits for the reference encodes

- [Big Buck Bunny](https://peach.blender.org/about/) © 2008 Blender Foundation. [Sunflower edition changes](https://bbb3d.renderfarming.net/) © 2013 Janus B. Kristensen.
- [Sintel](https://durian.blender.org/about/) © 2010 Blender Foundation, Durian Open Movie Project.
- [Tears of Steel](https://mango.blender.org/about/) © 2012 Blender Foundation.

The reference encodes resize the picture, encode MPEG-4 Part 2 video and convert audio to 48 kHz stereo AAC-LC. The Sintel encode also crops letterboxing and downmixes the English 5.1 track. For an excerpt, identify the film and edition, include the relevant credits and [CC BY 3.0 license](https://creativecommons.org/licenses/by/3.0/), and describe any further edits.

## Before adding a movie

1. Verify the specific release, picture, soundtrack and any added subtitles or overlays. Prefer CC0 or CC BY. Check that the terms allow the planned edits and publication. A free download or a purchased copy alone is insufficient. If rights are unclear, choose another fixture.
2. Record the title, creator, edition, source link, license link or public-domain evidence, required credits and changes. Record the source and encode hashes, command, frame rate, dimensions, duration and audio format. Verify audible sound and sync before counting a playback pass.
3. Keep media and captures local by default. Publish reproducible instructions and sanitized measurements. For shared footage include credits, license links and changes alongside the clip. Preserve required notices and avoid implying endorsement.

## Pick the next test by coverage

For endurance, run a continuous 90–120 minute single-file timeline from the cleared material. Check late seeks, audio drift, memory and end of playback. Respect the FATX file-size limit for disk tests. Label repeated content as an endurance test and playlist loops as reopen tests. Neither adds independent films to the sample count.

For more variety, prioritize a second full-height 16:9 film at native film cadence or sustained high-motion live action. Keep synthetic timing charts separate from movie results.
