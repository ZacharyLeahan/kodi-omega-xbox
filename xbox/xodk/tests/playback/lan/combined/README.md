# Combine coefficient decoding and the receive path

The [separate decoder and worker trials](../tuning/README.md) and [checksum trials](../checksum/physical/README.md) changed different work on the same CPU. Each improved the dense interval slightly. A combined experiment tests their interactions. The input, signed reader fallback, HTTP header, bounds checks, 2 MiB reader capacity, real audio, 720p display, half-pixel replacement and display clock remain fixed. No XODK archive was edited.

## Build identity and controls

Use the measured XODK 0.1.16-BETA, 128 MiB, regular-kernel control `f9ca3be1` from the [film matrix](../../movies/README.md), not an OXOS sample. In the same link response replace vlc.o with [denseescape.o](../../dense/README.md), leave both.o in place, insert [hint.o](../checksum/README.md) immediately afterwards and substitute [batch2.obj](../README.md) for the HTTP reader implementation. The reader pauses briefly only on an underfilled receive with enough data ahead. The checksum retains source validation. Reproduce individual host comparisons with the linked kits. Attribution and licenses remain with those sources.

The combined diagnostic XBE is `dc2881a7d89bd60c1c87c6314ba557720fa250968eccd7492cab32d81318b69b`, unstripped PE `e20abdd613287b7d8fb3b510f37551615d4c9e1b1b91a530b608101cdb03e340`. Matched code hash `309f254e3ab492c03b312964d7c464a28591790977f247e6dcebe025ae17ddba`. The paired reader factory and implementation each expect 104 bytes. The installed archive remains the fallback for other links.

Run `python -B check_stack.py CONTROL.rsp TEST.rsp` on the private response files before reusing the results. It checked the 712 to 713 argument change, six pinned input objects, and no unrelated response-line changes. Seven mutations and one deletion were rejected. This verifies the substitutions in this build only. The ABI guard and the [checksum PE checker](../checksum/inspect_pe.py) separately passed the linked executable. Do not disable the identity checks to accommodate a new build. Record the new identities after repeating equivalent checks.

## Tail seeks

Start the matching film on the wired LAN, play about 3.5 s, then seek once to 91% for Bunny Q3, 84% for Bunny Q5 and 93% for Sintel Q3. After natural idle retrieve the private trace. For [takes.py](../../meter/takes.py) provide the image and receipt paths for each labeled run. Preserve the [whole-trial counters](runs.csv) apart from [fixed source windows](windows.csv). Neither complete playback nor the position of a missing mixer block can be inferred from a seek.

* Q3 Bunny, 17 slots. The [signed control](../tuning/README.md) delivered 25.440 fps over 586–605 s with 3,392 ms of missing audio across the trial. The combined build reached 26.465 fps (+4.03%) with 2,560 ms missing. CPU still saturated. It needs 13.4% more throughput in that window.
* Q3 Sintel, 22 slots. Combined first, control second. 838–871 s reached 24.006 versus 23.219 fps over the same 792 timestamps. Total mixer shortages declined from 1,301 to 64 ms and queue-empty observations from 412 to two. The longest timed av_read_frame increased from 22 to 547 ms. The wall timer includes scheduling and does not locate a receive stall. Keep this as a regression risk. Neither run meets the sound gate.

* Q5 Bunny, 18 slots. Two stock-control seeks bracketing the change missed 448 and 363 ms of mixer audio. The checksum variant alone missed 299 ms. Combined, zero queue warnings, zero mixer misses, zero APU problems and all 719 + 569 intervals at two refreshes through both stress scenes. Measured CPU busy was 100.00% and 99.45% respectively. There is essentially no safety margin. A full-length replay is required.

The whole entries have different numbers of pictures before the seek. Compare only fixed source windows for timing. Use the decoder, HTTP scheduling and checksum substitutions as a single trial. The data cannot split out the interaction or elevate the checksum alone to a general SDK recommendation.
