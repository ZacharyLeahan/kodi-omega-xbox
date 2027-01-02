# H.264 weighted prediction in Linux under xemu

Start here for the [virtual lab in #127](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/127#issuecomment-8291586744) and [assembly trials in #131](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/131). Reproduce this single-worker test before changing any instruction or running parallel workers.

The test runs a static i386 ELF as Linux PID 1. It compares the [Xbox FFmpeg integration](../../../player/codecs/xbox_weight.h) at 8 and 16 pixels with a scalar reference, then exercises an experimental four-pixel MMX unidirectional predictor in [uni4.inc](uni4.inc). The prototype is isolated from player dispatch. This measures correctness on synthetic inputs. It gives no Xbox speed, full decoder, SSH, or physical Linux compatibility result.

## Reproduce

Use Python 3.10 or later with Clang and ld.lld on PATH. From this directory, use a fresh output path outside the checkout on every run. A compile-only check requires no emulator or private files.

~~~sh
python3 run.py "$HOME/mmx-build-01"
objdump -d "$HOME/mmx-build-01/init"
~~~

For a full run, install pycdlib 1.23.0 in a virtual environment. Put xemu on PATH and use a graphical session. The guest runs without a desktop. Supply the following files in a private input directory.

| File | Source |
|---|---|
| xromwell.xbe | [XboxDev Xromwell build-20250529-86f5473](https://github.com/XboxDev/cromwell/releases/tag/build-20250529-86f5473) |
| vmlinuz | [Alpine 3.18 x86 netboot vmlinuz-lts](https://dl-cdn.alpinelinux.org/alpine/v3.18/releases/x86/netboot/vmlinuz-lts), 6.1.128-0-lts |
| bios.bin | Local compatible OXOS BIOS, tested with 0.4.14 |
| disk.qcow2 | Standalone scratch Xbox disk without a backing file |
| eeprom.bin | Disposable emulator EEPROM |

~~~sh
python3 run.py "$HOME/mmx-run-01" --inputs "$HOME/mmx-inputs" --port 48939 --wait 45
~~~

The runner pins both download hashes, copies the disk and EEPROM, builds a hybrid ISO and starts a private xemu process with guest networking disabled. Keep all generated files private, including the 64 MiB guest RAM snapshot. Use an unused loopback port on a trusted host. If the marker is missing, inspect xemu.log and retry in a fresh directory with a longer wait. The strict check compares the complete record with [verified.json](verified.json). A compile alone cannot establish a guest pass.

The emulated Ethernet controller in xemu 0.8.140 rejected byte writes in [BootResetAction.c](https://github.com/XboxDev/cromwell/blob/build-20250529-86f5473/boot/BootResetAction.c). The runner adapts only the in-memory copy of that exact launcher, using aligned writes for the reversed MAC and a one-second menu timeout. Keep the generated disc emulator-only. A separate [emulator-side fix](https://github.com/PaulMDemers/ogxbox-linux/blob/main/patches/xemu/nvnet-cromwell.patch) is worth reviewing before maintaining a fork.

## Evidence and next check

Windows host, xemu 0.8.140, 128 MiB, Linux 6.1.128-0-lts i686. The reference header came from 45c87a5c098b443144369206f3da8e3aa1c4e631. The original and repackaged probe produced the same ELF SHA-256, f39b3107aa4951a4bdf6e1fbc21afa178e98020c2fbe39c00a503126f847f2ad.

| Set | Cases | Active pixels | Mismatches | Changed padding bytes |
|---|---:|---:|---:|---:|
| Existing uni and bi predictors | 336 | 32,256 | 0 | 0 |
| Four-wide prototype | 1,280 | 40,960 | 0 | 0 |
| Combined | 1,616 | 73,216 | 0 | 0 |

The prototype covers height 8, pitches 1344 and 1408, offsets 0 and 31, shifts 0 through 7, eight weights and five offsets. The check covers the initialized destination region. It cannot catch all overreads or writes beyond that region. After scoring, a deliberate one-byte corruption produces exactly one difference. The rolling output checksum is 2774177068.

Next reproduce the combined result on a Linux host. Report tool versions and any missing inputs. Extend coverage to guarded buffers and actual decoder inputs before proposing a change. Use matched native Normal-mode hardware measurements under [#125](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/125) for performance decisions. No physical test or release change is part of this probe.
