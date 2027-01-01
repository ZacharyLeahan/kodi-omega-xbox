# Omega Beta 2 · private qualification

[Engineering handoff](CODEX-HANDOFF.md) · [Public integration](PLAYBACK-RELEASE.md) · [Overnight queue](HARDWARE-QUEUE.md)

## Integrated follow-up

The [local 720p series](xodk/tests/playback/integration/local-pair/README.md) uses a new private build. At `4ea9c3017c` the audited XODK HD executable is `c002dfe343909ec8c77b9cee2044cc466ca47969f68be4a8999dd5182ab66e09`. It includes the TX and seek changes, Watch cache, FTP indicator, controller and navigation work. The private ZIP SHA-256 is `26de36df53164f7d1c0266fa2013a861621b948c9a12246f85387523c59c0b69`. The frozen packager was adapted locally for its location and to permit the queue and comparison documentation changes only. The 2,101 entries including the portable marker passed extraction checks. Hardware ran the matching staged files with a test profile. A fresh install from the ZIP still needs testing.

Keep the original image and its observations below. Select a release image explicitly and repeat qualification on that image. Do not transfer the frozen build's results to this executable.

## Original handoff

**Private physical result, January 1, 2027.** The release code, lab programs, installed settings, archive and recordings remain outside this documentation PR. The source revision below is local. An ordinary checkout of main cannot recreate this exact candidate yet. See the [two build paths](CODEX-HANDOFF.md#build-and-verify) before running any commands. The [measurement index](xodk/tests/playback/integration/beta2/README.md#interruptions) identifies the source files, HDMI captures and measured outcomes.

This is the candidate for [milestone 1](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/117). It targets the upgraded 128 MiB original Xbox. Keep the existing dashboard and its profile in place. Run the complete extracted folder as a separate application. Exiting the title returns control to the dashboard. The portable marker creates a fresh profile beside the executable. It does not import dashboard credentials, databases, networking settings or the lab movie library. Rollback consists of launching the existing dashboard again.

## Frozen image

| Artifact | Identity |
| --- | --- |
| Source | `24f10dd8492ec93c3cd2f123e04dd6d02b6cf5a7` |
| Release XBE SHA-256 | `c535b0a32508f74685f6a3cb4fbfdee37e390055a9c97d29d62b01791f73b63a` |
| PE SHA-256 | `8e3c6880924bd9e05c83d2d4d1776cfeccbc8cf7c03d79e292a8a5586ff5843a` |
| Shared PE/XBE executable section SHA-256 | `e4fe22acf2a79b4d16d6d1c6f24c837a972aca55855bb3cdb7d2a8f0a57af1f5` |
| ZIP SHA-256 | `c6fc3be0369c07eb4d136e1dc157cc2b71e5ff1f4edf4a88e36be2b94afb727f` |
| External manifest SHA-256 | `fc2eb47aeb6d44fe66e98e3212cee05c3bee7dac89b40b1f34eb3360da53d1dc` |

The archive contains 2,101 files, 49,417,485 bytes extracted. The clean detached checkout used the normal HD menu build, no manual relink, clock override, OXOS, recorder, network observer, emulator substitution or playback diagnostics. Release inputs include [XODK 0.1.16-BETA, LLVM 21.1.8 and FFmpeg n9.1 with selected n4.4 routines](xodk/player/codecs/README.md). Use the [application instructions](README.md#xodk-application), pinned dependencies, Ninja and `-DKODI_XBOX_HD_MENUS=ON`. This run used pre-fetched sources and the existing verified FFmpeg install. The packaging commands below require the **local frozen source** and its matching build output. Run from that clean repo root. Set `WORK` to a scratch folder that already exists outside the checkout. Both the audit filename and the package destination must be new. Keep a separate evidence checkout for the later test harnesses.

~~~sh
python -B xbox/xodk/tests/playback/integration/audit_release.py xbox/build/omega-xodk --report "$WORK/audit.json"
python -B xbox/tools/package_candidate.py xbox/build/omega-xodk "$WORK/beta2" --audit "$WORK/audit.json"
~~~

The audit checked the actual TX instructions, HTTP reader ABI, TCP checksum route, timing code, all 14 decoder objects and executable section agreement. The package verifies the source revision, notices, certificate bundle, staged files and round-trip extraction. The digests identify this run. Compare a rebuilt image independently before reusing these measurements.

## What changed after the main integration

* [XODK NIC handoff](xodk/tests/network/bulk/RESULTS.md) protects the short interval in which a single CPU publishes pending TX descriptors. The driver stays pinned. Omega leaves the installed SDK untouched. Lab observations found five premature releases across the FTP and standalone tests versus zero in the paired guarded runs. The broader disconnect remains under observation.
* [Local seek refill](PLAYBACK-JOURNAL.md#97--shorten-local-refills-without-starving-dense-scenes) uses a complete MP4 index to shorten the wait on moderate 720p30 MPEG-4 Simple seeks. The original buffering remains available on every request. No change to picture reconstruction, audio clock or steady-state cadence.
* Existing [attribution and licenses](LICENSE-CREDITS.md), [film sources and rights](OPEN-MOVIES.md) and [encoding guide](BLURAY-ENCODING.md) apply. The archive excludes source media, recordings, test titles, diagnostic code and private configuration.

## Physical test conditions

733 MHz, 128 MiB, regular kernel, 720p60 scanout. The Xbox used wired Ethernet. The Windows host and its local range server used Wi-Fi. The host sent original bytes. The Windows companion used direct S3 controllers and paired Cam Link video and HDMI audio. Movie tests launched the exact candidate via an isolated portable lab profile, distinct from the empty profile in the ZIP. Checks before and after playback replace continuous player polling. The recorded pictures and audio measure output. They cannot count internal queue underruns or CPU cycles.

### Connection and timing controls

The packaged XBE uploaded and downloaded the hash-verified 607,868,280-byte Q3 file in 100.076 and 58.841 seconds. The maximum readback callback gap was 75 ms versus 18.108 s on the failing control. Echo replies during the sampled interval were 145/145 each from Xbox and gateway. Post-transfer TCP connect took 14.19 ms and the FTP greeting 6.24 ms. Authenticated FTP and HTTP both recovered. A second clean protected image also passed.

The [APU and scanout reference](xodk/tests/playback/integration/beta2/README.md#reference-and-sd-checks) estimated 53.07 ms of common-path picture lead. On the candidate, 14 simultaneous flashes and sounds over HTTP gave 62.08 ms raw median lead, +9.01 ms relative median, 10.04 ms relative absolute p95 and −0.10 ms first-to-last change. A separate guarded build measured +0.97 ms relative. Treat this as a relative test with between-run variation. Applying the full raw offset as a playback correction would be misleading.

### Two hours over HTTP

[Every numbered picture](xodk/tests/playback/integration/beta2/README.md#interruptions) appeared in order, including 11 verified resets, across a single 4,313,654,568-byte MP4. It repeats Big Buck Bunny Q5 with stereo audio on a continuous 7,200 s timeline. This exercises long playback and both file-size boundaries without an external transcode. It is not a feature-film trial. The app finished and returned to idle. Free memory was 64,483,328 bytes before and 64,487,424 after.

**One interruption prevents a clean pass.** At source picture 203,252, about 1:52:55 into the movie, the output held one picture for 250 ms and the next for 66.7 ms. The same two pictures in each of ten earlier cycles had ordinary two-refresh holds. The [audio offset changed by 256 ms](xodk/tests/playback/integration/beta2/README.md#interruptions). Decoding the original HDMI track in 10 ms stereo windows showed 25 consecutive windows below −65 dBFS, starting at receiver time 6781.032 s. The corresponding source region remained active (minimum about −34 dBFS). Sound and motion continued together. Do not attribute this to the codec, driver or Wi-Fi from this recording alone. The HTTP server reported a continuous payload request, sampled only once per minute.

Three receiver timestamp anomalies elsewhere affected five measurable boundaries. The decoded IDs were contiguous across all three. Among 215,998 possible complete holds, [215,991 were exactly two refreshes](xodk/tests/playback/integration/beta2/README.md#interruptions), [two were prolonged and five are uncertain](xodk/tests/playback/integration/beta2/README.md#interruptions). Both 30 s windows around 2 GiB and 4 GiB passed 900/900. The candidate branch’s endurance scorer rejects strict certification. Diagnostic scoring with `--inspect-ties` preserved all timestamps, recovered 14,114 out of 14,400 sound clocks and flagged exactly one large offset change. The routine detector found zero deep mutes in the 1,273,858 *stable active* windows. It excluded the interruption, which is why the offset and direct PCM checks matter.

### Complete movies on the same Release

All six runs ended at idle with stereo AAC. A burned-in resolution label can describe the master even after resizing. The source column below describes the actual decoded bitstream, distinct from 720p60 display output.

| MPEG-4 Part 2 source | Transport | HDMI picture evidence | Audio and verdict |
| --- | --- | --- | --- |
| [Bunny Q3, 1280×720p30](xodk/tests/playback/integration/beta2/README.md#numbered-film) | Local | 19,037/19,037 numbered pictures, 19,035/19,035 exact holds | +15.5 ms waveform progress. Clean. |
| [Bunny Q5, 1280×720p30](xodk/tests/playback/integration/beta2/README.md#numbered-film) | HTTP | 19,037/19,037 numbered pictures, 19,035/19,035 exact holds | +16.88 ms. Clean. |
| [Tears of Steel Q3, 1280×572p24](xodk/tests/playback/integration/beta2/README.md#film-cadence) | HTTP | 12,633/12,633 normal identifiable holds | +18.25 ms. Clean where measurable. |
| [Sintel Q4, 1280×546p24](xodk/tests/playback/integration/beta2/README.md#film-cadence) | Local | 15,469/15,469 normal identifiable holds | +22.5 ms. Clean where measurable. |
| [Sintel Q4](xodk/tests/playback/integration/beta2/README.md#film-cadence), [repeat](xodk/tests/playback/integration/beta2/README.md#film-cadence) | HTTP | 1,233 ms hold at 793.208 s, then 850 ms at 185.125 s on the repeat | −725 and −299 ms alignment steps respectively. Both failed. |

The unnumbered films allow partial matching only. At 24 fps the expected cadence alternates two and three refreshes. Measure waveform progress separately from lip sync. A clock-bracketed score can miss an entire stall during loss of alignment. See [the independent picture measurements](PLAYBACK-JOURNAL.md#101--separate-reliable-cadence-from-an-interrupted-audio-match) and [sender evidence](PLAYBACK-JOURNAL.md#102--trace-the-second-sintel-hitch-from-the-other-end-of-the-wire). The second Sintel interruption coincided with 2.76 s of stalled writes, retransmission and TCP recovery inside one request. The location of loss remains open. Prioritize local files for uninterrupted viewing. Q5 is a useful HTTP starting point on this hardware. These tests do not qualify arbitrary bitrates, all 720p codecs or stock 64 MiB consoles.

### Controls and timing

| Visible seek from command to destination | 68% | 13% | 88% | 28% | Two-tick holds after landing |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Main, local Q3](xodk/tests/playback/integration/beta2/README.md#controls) | 1,271 ms | 1,049 ms | 1,093 ms | 812 ms | 589/589 |
| [Candidate, local Q3](xodk/tests/playback/integration/beta2/README.md#controls) | 977 ms | 833 ms | 1,096 ms | 581 ms | 610/610 |
| [Candidate, HTTP Q5](xodk/tests/playback/integration/beta2/README.md#controls) | 1,411 ms | 1,133 ms | 1,248 ms | 885 ms | 561/567 |

Two opens per path showed frame zero at 777–796 ms [locally](xodk/tests/playback/integration/beta2/README.md#controls) and 951–1,002 ms [over HTTP](xodk/tests/playback/integration/beta2/README.md#controls). API seek and pause requests, HDMI scoring and S3 Stop. Landing error was 6–28 ms. All four pauses held and resumed on the next numbered picture within 102–136 ms. Each Stop removed the picture and returned to idle. This tests resume from pause. Cross-boot bookmarks require separate testing. The HTTP 88% seek showed six uneven holds after the first second. The longest was four ticks. The two controls differ in encode and transport. Only the local Q3 pair measures the seek change.

The [first](xodk/tests/playback/integration/beta2/README.md#reference-and-sd-checks) and [last](xodk/tests/playback/integration/beta2/README.md#reference-and-sd-checks) independent reference recordings measured 53.066 and 53.077 ms of common-path lead. Applying those estimates to the **same** 14-event movie gave +9.012 and +9.002 ms. This bounds the reference repeatability for this setup. It is not a second playback or an absolute measurement at the display.

### Reproduce the interruption checks

These commands refer to the **local evidence checkout** at `99f6bcb777`. A fresh public clone has the [ordinary ten-minute film scorer](xodk/tests/playback/integration/README.md) and the [scope film audit](xodk/tests/playback/integration/films/README.md). Neither validates cycles in the endurance fixture. The ordinary scope audit excludes stretches with large audio clock jumps. If the private tools or exact files are unavailable, preserve that gap.

From `xbox/xodk/tests/playback/endurance` set `Q3` and `Q5` to the verified open film files, `WORK` to a fresh private directory, `CAPTURE` to the paired two-hour recording and `XBE_SHA256` to the tested digest. The original host used Python 3.12.10, PyAV 19.2.0, NumPy 2.6.0 and FFmpeg 9.0.2. Review this revision’s endurance README for the injection and synchronization checks. Prepare fixtures and analyze existing captures offline. Reserve Xbox runs for the [agreed schedule](HARDWARE-QUEUE.md).

```bash
python -B make_soak.py "$Q5" "$WORK/soak.mp4"
python -B verify_soak.py "$Q5" "$WORK/soak.mp4" "$WORK/packet-audit.json"
python -B ../labels/digits.py "$WORK/glyphs.npz" "$Q5" --source "$Q3" --out "$WORK/training"
python -B soak_score.py "$CAPTURE" --source "$WORK/soak.mp4" --model "$WORK/glyphs.npz" --xbe "$XBE_SHA256" --out "$WORK/full"
```

Check the generated file against [L120](HARDWARE-QUEUE.md). The mux trims 13 pictures per complete cycle for AAC alignment. Count 11 cycles of IDs 0–19,023 plus IDs 0–6,735 and one initial AAC priming edit. Use global index modulo 19,024. The first video packets at or beyond 2 and 4 GiB are pictures 110,519 and 214,627. Test from a range server. The file exceeds FATX limits.

For the separate `peerS4` repeat, run from `xbox/xodk/tests/playback/integration/films` with the matching source and paired Sintel recording. Re-establish both offsets on any new capture. This search compares all nearby spatial candidates without predicting frame numbers from the disrupted audio clock.

```bash
python -B gap_frames.py --source "$SOURCE" --capture "$CAPTURE" --output "$WORK/peer-gap" --capture-start 188 --source-start 183.5 --seconds 5
```

### Short checks on January 1, 2027

* [Local 720×404p30 MPEG-4 Simple, AAC](xodk/tests/playback/integration/beta2/README.md#reference-and-sd-checks) reached all [600 consecutive IDs and 598 ideal holds](xodk/tests/playback/integration/beta2/README.md#reference-and-sd-checks) with no receiver audio timestamp gap. A [second open](xodk/tests/playback/integration/beta2/README.md#reference-and-sd-checks) showed two different two-line English SRT cues at the expected times. No embedded subtitle claim.
* The seeded test profile returned ten MCP tools, six Home sections, 36 library movies, two photo fixtures and one FLAC. The Play catalog returned 2,759 entries, 194 Insignia-supported, 126 matchmaking and 17 couch results. These are catalog counts. Live player counts were unavailable. No game executable launched.
* Before the final clean rebuild, the matching executable section also passed direct S3 navigation to the Play Insignia filter and two fullscreen photos. HDMI analysis of the FLAC identified left-only 440 Hz, right-only 660 Hz and both together. This was a focused check on the earlier image.
* Native YouTube returned two saved subscriptions. Search failed before results. Opening the test ID failed before decoder startup. The player stayed idle. No service availability, clock diagnosis or codec speed follows from this check. The test made no clock change.

For attribution, see [earlier Xbox HD support](https://kodi.wiki/view/Archive:XBMC_9.04_point_release), the [ledger](VIDEO-OPTIMIZATION-LEDGER.md), the open movie credits and the [project disclosure](../README.md). All hardware observations here came from one rig. Independent replication remains open.

## Installation and personal use

The private installation is a separate application. From Home, open **Apps → OmegaBeta2** and press A. Use the power menu's **Exit** command to return to the existing dashboard. No BIOS, dashboard replacement, profile migration, test server or clock adjustment is required. The new Home screen starts with empty shelves. Add sources in its own profile.

The installer required an unused target, staged the executable last and read back each of 2,101 files. A second verification compared the entire installed tree with the ZIP before first launch. A direct cold launch created portable settings and a log. The controller returned to the original dashboard, verified through its active executable and game shelves. A second launch from the Apps tile and another ordinary Exit succeeded. The private first-launch and Apps recordings have SHA-256 `12c9007cdd1c93044ba0e97d0ad6ac3417499946bda69cf17aff77c3024a22ab` and `ee0f0ac164e1ef28bc5456bf0d2e78cab850913dbb620184e8f5bf5456c2fa57`.

**Decision.** Ready for personal testing on this 128 MiB console. Hold public sign-off. During the next several days, record whether an issue survives a reopen or a return to the original dashboard. Include transport, elapsed movie time, action and whether the interface and other services still respond. Leave credentials and private paths out of reports. Check an actual game handoff, saved-position resume after relaunch and library persistence. The [hardware queue](HARDWARE-QUEUE.md) preserves the remaining work.

### Personal video feedback closed January 1, 2027

[Feedback on #117](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/117#issuecomment-8289849888)
records good picture quality and seeking on the MPEG-4 Part 2 720p examples
and poor playback on the H.264 example. The Watch check showed missing
stream details on a different dashboard executable. Keep these qualitative
observations separate from physical scores for the frozen XBE.

Next, compare the same Sintel Q4 window near 185.125 seconds on local disk
and fully wired HTTP with the frozen player. Capture paired HDMI audio and
video plus sender timing. A clean excerpt cannot clear either full-film failure.
Run [F3](HARDWARE-QUEUE.md#short-daytime-checks-for-personal-feedback) separately
and review the fixes before choosing the release contents. F3 lacks the private
TX protection and local seek refill. Preserve the control. If the image changes,
create a fresh qualification series before long runs. Verify game launch, library
persistence and saved-position resume after relaunch on the selected image.
The later integration handles console names separately from game metadata. See the local series above.
