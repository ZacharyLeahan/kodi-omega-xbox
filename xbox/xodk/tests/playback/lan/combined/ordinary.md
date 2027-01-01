# Ordinary build of the combined candidate

> Historical lab recipe for the separate research checkout. The [integrated application](../../../../../README.md#xodk-application) now builds the objects and packages the XBE directly. Use the [new physical checks](../../integration/README.md) for the complete clean run. Do not apply the response-file recipe to the integrated player.

This is a separately linked **uninstrumented** Release, not the measured XBE used for [the three tail comparisons](README.md). It starts from the paired [clean build](../../release/README.md) at `9dd70f663995b46ed72f9564b0c9e2c86150a2eb` with ring, lean, align, part2, pace and priority enabled. No selector, receipt file, lifecycle logging, test-only FTP operation, trace, timer override or OXOS sampling. Verification covers the exact objects used in this trial. No SDK installation or production defaults change.

## Reproduce

1. Build the ordinary Release with the pinned dependencies. Use the ordinary Ninja graph and the same unaltered HTTP reader header. Use `ninja -C WORK/o -t compdb -x CXX_EXECUTABLE_LINKER__xbmc_Release` to expand the final link rule. Retain only its trusted object and archive arguments after `-out:xbmc` and before the trailing shell command. Use forward slashes, paths without spaces and the same relative working directory. Keep this response private.
2. Verify a control relink first. This lab reused the clean object tree after a selector test, recompiling only the two selector consumers with their original Release definitions, includes and flags and without OMEGA_YOUTUBE_TRACE. Compare the entire PE code section against the ordinary control. The anchored control `c69260c1` and the new control `1408c69b` matched all 17,263,104 raw .text bytes. Whole-file hashes differ. An earlier attempt named the link output nightCopy.exe. This lengthened the exported module name in read-only data, shifting import addresses and changing 826 code bytes. It was never deployed. Link to the same basename `xbmc` in a separate directory before making a copy for packaging.
3. Supply the three private host-tested i686 objects from [the measured build recipes](README.md). The following command takes an **ordinary** 736-argument input and writes a new local response. It rejects unexpected reader names, observer objects, changed supplemental hashes and unsupported argument layouts. It reproduced the actual 737-argument response byte for byte. Seven negative tests covered extra inputs, changed kernels, missing HTTP reader, flags, object order, missing object and a known observer name. Independently verify the full control. Filename checks cannot certify arbitrary binaries.

~~~sh
python -B ordinary.py ORIGINAL.rsp EXPERIMENT.rsp PATH/denseescape.o PATH/hint.o PATH/batch2.obj
~~~

4. Use the unchanged LLD flags from the release graph. Make a fresh copy of the linked executable, perform the original XODK import and unwind checks, strip a copy, convert with cxbe and run [the HTTP ABI guard](../../lifecycle/verify_http_abi.py) and [checksum call-path verifier](../checksum/inspect_pe.py). Check the absence of all measurement hooks in the package and keep the clean PEs and images separate from measured ones. Exact object hashes can change on rebuild. Requalify a new set rather than overriding a failed check.

## Identities

* Unstripped candidate PE `1221ef338d888ca174d67e0d6905fdeae84de5a5cc168dfd93df4c6db004192d`
* Candidate XBE `81996438605d457d50dfbd0bb1b6e42f0ca9d32e837a3517c6dc171da6515458`
* Matched executable code `edeaea5ba7989d8b5ce8338beb7fb6dcb0b590d4a0e0d237f6b54eefa3a7f827`

Both HTTP class sizes were 104 bytes. The binary checks are prerequisites. A launch, independent capture and sustained playback are separate evidence.

## Regular-kernel physical confirmation

After the [complete measured Q5 movie](full/README.md) passed, the clean XBE `81996438` opened the **same** unchanged wired Q5 file. It had 63,967,232 bytes free before playback and 64,487,424 after playback. The seek at about 3.5 s requested 84% (533.035 s). Recording started after the request. The title reached idle at natural completion. No application counters or profiler were active. The query acknowledgment cannot measure the visible seek latency.

* [Cam Link picture labels](full/clean-hdmi.csv). The first visible picture read 15,994, the last 19,036. All 3,043 numbers appeared consecutively. Every one of 3,041 fully observed interior onset intervals occupied two refreshes. Median, p95, p99 and worst were 33.333 ms and the observed rate was 30.0001 fps. All 440 unread samples were after the final movie label. There were no missing samples between the endpoints. The capture started at source time 533.133 s, about 98 ms after the target on the media timeline. Earlier pictures may have preceded the camera.
* [Timing](full/clean-clocks.csv). All 202 audio windows matched from 533.6 to 634.1 s with 2.75 ms relative progress change and no detected gap in capture timestamps. Median apparent picture lead was 27.42 ms (p95 28.63). The [three measured excerpts](full/clocks.csv) have higher apparent lead. Seek history, receiver and startup conditions differ, so the difference cannot be assigned to instrumentation.
* [Deep-mute screen](full/clean-sound.csv). No deep mute in 23,400 overlapping windows of comparable active audio. A 21.33 ms mute injected into a private in-memory copy was detected. Another 1,540 quiet windows and 2,230 outside or uncertain windows remain unscored. This check cannot rule out small clicks, alignment bias or channel-specific errors.

Reproduce the [label reading](../../labels/README.md) with Q3 templates checked against Q5 and run [clockmatch.py](../../labels/clockmatch.py) with the original Q5 reference. From the labels directory run `python -B continuity.py B5.mp4 CLOCK_FOLDER cleanQ5tail.mp4 --q5-tail --out NEW.csv`. This option requires these exact source and HDMI hashes and all 202 matches. Full-film thresholds are unchanged. The previous ordinary Q3 output reproduced byte for byte.

The hardest observed tail passed with the counters removed. This is **one tail** with an intentional seek. The full Q5 result is still a measured Release trial. The clean Q5 run cannot supply mixer counters, CPU utilization or continuous memory measurements.

## Check the observation tables offline

Run `python -B audit_lan.py` here. [The clean launch record](full/clean-run.csv) ties the original file, second executable, coverage and capture together. The check joins it to the three independent clean observations and compares the measured capture digests, complete intervals and reference movie hash. It also verifies seven deliberate corruptions are rejected. This is a consistency check on the committed results. Recomputing the observations themselves requires the original camera recordings and measured trace.
