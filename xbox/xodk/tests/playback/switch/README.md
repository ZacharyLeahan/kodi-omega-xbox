# Media switching in xemu

[Thread creation and FLAC #49](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/49) · [Memory #11](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/11) · [Regression criteria #114](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/114)

## January 1, 2027 · harness control

[Samples](smoke.csv) from two new guest disks. One local AVC clip per boot. The clock advanced, held during pause, advanced after resume, landed past 45% and returned to idle Home after Stop. Navigation responded afterward. Both guest RAM sizes matched QMP. Neither XBE had the 64 MiB title flag. This only checks the existing compact playback harness. The AVI transition, audio output and release builds require separate evidence.

SHA-256 identifiers

* xemu `440b66ce03462360147333d5680f86934c8a8a4c177e656ed84233b7d87a02ad`
* Prior pagesLead2Stock.xbe `61b87ec34444d3e5cbece38142c996f9a13ca88d714255c9a0fb9a0ebb189dfe`
* b3020.mp4 `88f9a384ffcaf26f3c55818c2a96168a48294c33c0acbcc903f3855eef4f932b`

Keep guest images, credentials, personal paths and logs outside Git. Emulator timings do not establish physical playback speed.

## Audio controls

Run `python fixtures.py OUT --ffmpeg PATH` with a new directory and FFmpeg with libmp3lame. Tested with FFmpeg 9.0.2 on Windows. The two albums each contain 18 seconds per track at 44.1 kHz stereo. Track 1 is a 430 Hz test tone and track 2 is 730 Hz. Keep output volume low. The generator verifies the embedded PNG bytes and decodes 793,800 stereo frames per track on the host. It saves compressed and decoded hashes in audio.json. Copy only the tagged files to separate guest music folders by extension. Keep embedded.png off the guest. Confirm both album names, track order, clock movement, artwork and audio independently. A successful host decode alone says nothing about guest playback.

## First explicit setup scan on 64 MiB

Two fresh disposable 64 MiB guests, SD menus, optimized playback, RDRAND for xemu, TX handoff enabled. Start with an empty music library, configure two unlocked local roots in sources.xml, one per album. Submit setup start with activity scan_music, poll status and independently check search_albums and album_details. No song, album or path rows were injected in either comparison.

| XBE SHA-256 | Job | Albums | Ordered tracks |
| --- | --- | ---: | ---: |
| 64b8a56 baseline `eba49a7167e9acac6893bc73b05e4a42794a96a3c41b4eacdb13e58a244a385f` | scan_ended | 0 | 0 |
| Explicit source scan `6cf6ffaacd73d6b4150d6a9e4b0a503276e688676f8308db282337a37b420ada` | scan_ended | 2 | 4 |

The empty-string scan enumerated existing MyMusic paths. A separate control on the older player indexed both albums when only the two directory rows were pre-seeded. The fix uses the configured paths in the explicit setup job after the existing lock and busy checks. Scheduled scans and the video job are unchanged. The fixed guest returned art identifiers and played Signal 1 then Signal 2 to idle Home with no further command. Record this as clock and order evidence only. Cover rendering, audio output and the mobile UI are separate checks. The seed's older video DB produced SQL errors reading unrelated Home metadata in the baseline. Exclude those reads from music acceptance.
