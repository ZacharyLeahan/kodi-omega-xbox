# Scene-weighted Part 2 control

This offline test preserves the supplied open-film files. It addresses peaks in LAN playback of [Big Buck Bunny](../movies/CREDITS.txt). It changes the encoding choice during difficult scenes. It changes neither the player nor native YouTube. The movie is never transcoded during playback.

## Hypothesis and method

The full Q3 [LAN trace](../movies/movies.csv) incurred its first large deficit around 427 s and its two extended deficits around 543 and 586 s. Each cost interval includes the frames that led into and out of the deficit. Inspired by [MEncoder's Xvid quantizer zones](https://man.cx/mplayer%281%29/en), this test switches among complete packets from three previous encodes at I pictures common to all three files. This avoids relying on an encoder's rate-control override with constant quantization. The boundaries are fitted to this particular movie. A clean validation on another title would be a separate experiment.

| Half-open interval in seconds | Setting | Goal |
| --- | --- | --- |
| [420,452) | Q4 | Keep foliage and rapid motion while reducing residual work |
| [539,570) and [582,608) | Q5 | Reduce both dense credit sequences, including lead-in |
| Everywhere else | Q3 | Retain the higher-quality original packets |

These specific encodes use progressive 1280×720 Simple Profile at 30 fps, 1-second GOPs with some shorter intervals and no reordered pictures. Validate a common intra picture at each switch and **decode through all switches**. Matching codec names alone is insufficient. Keep the Q3 stereo track throughout.

## Reproduction

Use Python 3.12 with PyAV 19.2.0 and FFmpeg with libvmaf. Set FFMPEG to the absolute path to the executable. Use [the exact inputs](../vlc/inputs.csv). Run from this folder with scratch output folders outside the originals. Each output directory must be new.

~~~sh
python -B zones.py ORIGINALS NEW_ZONE_FOLDER
python -B zscore.py MASTERS NEW_ZONE_FOLDER QUALITY WORKLOAD NEW_SCORE_FOLDER
~~~

MASTERS holds the scaled reference input Bunny.mp4 before resizing. QUALITY contains B3.json, B4.json and B5.json from [the quality run](../meter/quality.py). WORKLOAD contains the three .texture.csv files from [the coefficient meter](../vlc/workload.py). The adaptive row selects each GOP's original coefficient census, conditional on exact decoded-output equality. Its quality row is measured by decoding the remux itself. No full-frame samples, raw packets or audio are distributed here.

## Result

[Packet and visible-frame check](zones.json). Q3 supplied 16,367 pictures, Q4 960, Q5 1,710. The new file is 525,010,021 bytes versus 607,868,280. All 19,037 reconstructed YUV420 pictures matched SHA-256 hashes of their selected variant. All 29,747 AAC packets retained bytes, timestamps, durations, priming and trailing trim. The initial remux retained 1,024 ticks on the last audio packet, where only 320 were valid. Reject that version. The corrected mux passes the shortened duration without telling the muxer to apply the demuxer's inferred padding twice. Re-demux every packet to check.

[Cost and quality](cost.csv). Inter coefficient symbols in [586,604) total 77,773,517 at Q3, 62,579,767 at Q4 and 48,875,820 at Q5. The Q3 comparison at [66,84) is 7,641,649. Count intra symbols separately. Symbol count describes entropy work only. The action section strains a different combination of residual-coded blocks, prediction, rendering and network delivery.

The complete 4,760-picture quality sample moved from VMAF 97.703 to 97.647 and SSIM 0.996810 to 0.996628. Credit VMAF was 100 for all three quantizers, yet mean luma PSNR dropped from 40.57 dB to 36.43 dB. In direct inspection of the 599.8 s source frame, the small white names remained legible at Q5, with more visible fine edge noise around the text. This frame carries a yellow 1920×1080 label inherited from the master. The encoded and measured resolution is 1280×720. One sample cannot show motion artifacts or prove visual equivalence.

**Status.** Host correctness and quality study only. Require separate physical LAN validation before recommending this as a workaround. No claims for other GOP structures, H.264 or a user movie library.
