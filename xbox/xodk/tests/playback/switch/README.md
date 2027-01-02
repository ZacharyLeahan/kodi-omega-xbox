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
