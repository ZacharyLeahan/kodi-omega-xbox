# Independent HDMI picture counts

The provided [Big Buck Bunny](../movies/CREDITS.txt) source already carries a bright frame number on a dark strip. The label advances from 0 to 19036 even on otherwise identical pictures. No test overlay, source edit or code in Omega is required. The yellow 1920×1080 label belongs to the master. These inputs are 1280×720p30. This check does not apply to Sintel, Tears of Steel or an unrelated YouTube stream.

## Read the numbers

Use FFmpeg, NumPy and Python 3.12 in a private scratch folder. PyAV 19.2.0 is needed to check camera timestamps. Put the original 1280×720 Q3 input and camera MP4s in separate folders. The templates and decoded labels are generated locally. Example from this directory with paths replaced by your own inputs.

~~~sh
python -B digits.py glyphs.npz Q4.mp4 Q5.mp4 --source Q3.mp4 --out validation
python -B digits.py glyphs.npz control.mp4 ordinary.mp4 --out labels
python -B pairdigits.py labels control.mp4=control.bin ordinary.mp4 --out observed.csv
~~~

The template pass checks all original labels and a blank negative case. The digit positions depend on label length. At each position the tool compares normalized coverage with each possible digit and requires both a minimum similarity and a margin over the runner up. No initial offset, next-frame expectation, timestamp, receipt or monotonicity constraint enters the classifier. An initial 0.80 threshold rejected 23 correct Q3 labels. The revised 0.70 with a 0.020 margin read all 19,037 training labels. On the independent Q4 and Q5 encodes it read 19,037 of 19,037 in each, including the carry at 9,999. Both held-out minima exceeded 0.738 similarity and 0.030 margin. These encodes share underlying artwork. Do not reuse the thresholds on new label styles without recalibration.

## Validate the interval count

[Camera pairs](label-receipts.csv) compare directly against the matching [physical console traces](../movies/movies.csv). Five recordings, 7,505 accepted Cam Link samples, **3,650 of 3,650** comparable onset intervals identical down to a refresh. The first accepted label can have started before capture. Exclude that onset and its ambiguous hold. The last onset is valid but the final duration is unknown. This leaves N−2 comparable complete intervals for N consecutive labels. One capture had an independent 230 ms audio discontinuity. Its video timing remained intact. Check decoded PCM frame length against the next block start. Reading only container packet duration hid the discontinuity.

Even in the remote Q3 credit sequence, the method distinguished the one-, two-, three-, four- and five-refresh holds. The complete interior ran at 26.58 fps there and 30.00 fps on disk. These two camera excerpts begin at different source offsets. Use the matched physical intervals for comparative rates. The camera confirmed the different durations of the same pictures that the respective traces saw.

For an ordinary build, reject unconfirmed labels **inside** the movie or nonconsecutive IDs. Review first and last IDs, duration and PTS independently. `video_timing_valid` checks gap-free readings and plausible near-60 Hz sample spacing, not full-movie coverage. Inspect the recorded picture if a digit is ambiguous. Never infer that an unreadable number must have been the next one. Check audio with the [separate timing procedure](../meter/hdmi-observations.md). A registration pass cannot prove continuous sound.
