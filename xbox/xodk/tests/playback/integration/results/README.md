# Physical acceptance evidence, 1 January 2027

[Replay procedure](../README.md) · [Blender Foundation and Sunflower credits](../../movies/CREDITS.txt) · [Source digests](../../vlc/inputs.csv) · [Counter build](../../lan/combined/full/README.md)

The Windows companion recorded the physical Xbox through the Cam Link with its paired stereo input, preserving receiver timestamps. The Xbox used the regular kernel, a 733 MHz CPU and 128 MiB of memory. We used one scratch title, an isolated portable profile, a direct S3 receiver and a private HTTP byte-range server. The XBE and the serving host were checked against the recorded file digests. Captures and private execution logs stay outside the repository.

## Build identity

[Builds](builds.json) records SHA-256 of the PE, XBE, executable section, shared decoder objects and fresh dependencies. The HD builds selected `KODI_XBOX_HD_MENUS=ON`. SD used OFF. These were ordinary single-config Release builds with XODK v0.1.16-BETA, LLVM 21.1.8, NASM 3.02, Ninja and Windows Python 3.12.10, built under MSYS2 with a preinstalled SDK. All code targeted Pentium III. No xemu entropy, OXOS sampling, playback counters, format selector, forced clock or manual relink. Main was separately linked at the recorded revision with the plain HTTP layout and the same display setting. Its unmodified executable is the comparison baseline.

The first integration used the existing n9.1 prefix. A separate clean application build with freshly compiled n9.1 archives matched its executable section byte for byte. Whole-file digests differ. HTTP and checksum object hashes include build-specific information. Their disassembly and relocations passed the same pinned comparisons. The watchdog revision changed player code. Its executable section matched across both prefixes, distinct from the earlier image. See the [ordinary build](../../../../../README.md#xodk-application) and [audit](../README.md).

## Read the tables

* [Films](films.csv) records exact identities. N means wired HTTP, L means disk. B, S and T identify Big Buck Bunny, Sintel and Tears of Steel, followed by the MPEG-4 Part 2 quantizer. The last two memory samples are available bytes while idle before and after the movie. The RPC acknowledgement and the first post-capture idle check are in seconds after the call. Neither measures first picture or movie duration. No in-flight requests during these films.
* [Bunny](bunny.csv) scores every readable source number on the 720p60 recording. Counts exclude the potentially clipped first onset and last hold for interval statistics. The holds column groups observed intervals by refresh count. The ideal count further requires consecutive source IDs. Source speed measures elapsed media time over receiver time. Rate measures actual visible changes per second. A correct mean rate alone cannot pass the test.
* [Clocks](clocks.csv) measures picture time minus matched audio time in ms. Positive means picture leads. Progress change compares audio advancement to receiver time between the first and last matched regions. It includes any whole-player slowdown. A large slowdown on main does not imply the two streams separated by that many seconds.
* [Sound](sound.csv) tests 16 ms windows every 4 ms on aligned audio, after allowing for gain and 2 ms timing uncertainty. Quiet material and unreliable alignment are excluded. A loss greater than 24 dB counts as a hit. Adjacent hits overlap. The positive control injects a 21.33 ms mute in RAM. The test cannot count internal mixer or device underruns, rule out shorter defects or calibrate HDMI delay.
* [Controls](controls.csv) records two additional opens, forward and backward seeks, pause, resume and Stop per pair. Observe progress in the recording independently of acknowledgements. Stop uses direct S3 B. The acknowledgement includes the controller helper, and label loss is checked against a separate idle query. Full-film and control captures are separate.

## Matched LAN comparison

Both runs used the same 383,328,970-byte Q5 MP4 with 48 kHz stereo AAC, hardware, 1280×720p60 output, source host and network. The server recorded an uninterrupted response through the last byte in each run, alongside short probing requests. All labels between the endpoints were readable. All saved receiver intervals were 16.667 ms to three decimal places and the decoded audio timestamps had no gaps over 15 ms.

| Observation | Clean main, `5da0f88d57` | Clean integration, `852b8e1c65` |
|---|---:|---:|
| Source pictures observed | 18,646 / 19,037 | 19,037 / 19,037 |
| Consecutive, two-refresh intervals | 8,283 / 18,644 | 19,035 / 19,035 |
| Media span of 634.5 s on receiver | 662.664 s | 634.497 s |
| Hold p50 / p95 / p99 / worst, ms | 33.333 / 50 / 66.666 / 1,233.328 | 33.333 throughout |
| Holds at least 100 ms | 67 | 0 |
| Matched audio windows | 1,165 / 1,251 | 1,241 / 1,269 |
| Deep-mute hits / tested windows | 29 / 93,408 | 0 / 113,025 |
| Median / p95 apparent picture lead, ms | 43.13 / 61.29 | 39.52 / 46.45 |

The clean integration clock matches span source 0.633 to 634.133 s with up to 3 s between matches. Observed lead ranged from 32.395 to 47.693 ms. Apparent audio progress changed by +15.75 ms relative to receiver time. This cannot establish the calibrated 50 ms bound. Separate measured XBE `dc2881a7` reported no loss in 30,438,400 monitored mixer frames, no APU drops or underruns, 69.43% CPU busy and 25.62 MiB minimum sampled free memory. Only that image carried those counters.

An independent check of the two LAN control cycles found a visible first picture within 963–991 ms, four seek landings within 28 ms of target after 910–1,404 ms and visible resumption within 109 ms. Both stops returned to idle. The server accepted range changes. One run of each full film is evidence for the named inputs and build. It cannot certify arbitrary feature-length content.
