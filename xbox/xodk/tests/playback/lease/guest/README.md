# Inactive planar texture retirement in xemu

The exact 128 MiB control and retirement diagnostics both passed playback controls and natural EOF in disposable xemu guests. Use this as a lifetime and image regression test. Runtime, resource use and sound on an Xbox require independent physical measurements.

## Matched local movie

Both runs used the same numbered 20-second H.264 High chart at 1280×720, 24 fps with AAC. The guest produced an SD image. Kodi returned a 640×480 square-pixel JPEG containing a 640×360 picture. The source SHA-256 was `c1952e2e771cdb4e74cb15e5ea16c2defad693df552341f448f8547afc7ac002`.

| Natural EOF | Control A1 | Retirement A2 |
|---|---:|---:|
| Decoded and recorded pictures | 480 | 480 |
| Distinct PTS with both swap serial and display event | 480 | 480 |
| Direct draws | 258 | 320 |
| Copy fallback after surface bank mismatch | 222 | 160 |
| Ring busy or unclassified fallback | 0 | 0 |
| Allocated decoder slots in last draw | 13 | 13 |
| Retired inactive texture sets | 0 | 319 |

Both traces contained every expected PTS from zero through 19,958,333 µs. Swap serials and display event numbers increased strictly. No lost, pending, failed swap, late, overflow or dry-queue event was reported. The direct proportion rose from 53.75% to 66.67% in this single pair. Emulated scheduling can change queue depth. No physical speedup or HDMI result follows from these counts.

The renderer rotates three texture sets and keeps the current one live for redraw. After 319 successful detachments, at most two sets can still be detached at the final draw. At least 317 detached sets therefore received a subsequent binding during the movie. The trace records totals. It cannot tell which set was first, whether a given PTS used a direct draw or the instant a particular decoder allocation was recycled.

## Controls and visible image

On both boots, launch the chart via the local media RPC, pause, check a stable position, seek to 45% while paused, hold, resume, then Stop. Verify idle Home and a working RPC. Retrieve `screen.bin` immediately after each close because the next close replaces it. Reopen on the same boot and allow natural completion without screenshots or further seeks. Check Home and navigation again. The [control samples](controls.csv) and [trace summaries](traces.csv) retain the actual observations, trace hashes and exact XBE identities.

The first control harness rejected the SD screenshots because it expected HD. A fresh control boot repeated only the Stop sequence with the dimensions corrected. The media clock held at 9.000 seconds across the paused seek in all three boots. Each trace's first post-seek draw was 9,000 ms, and playback advanced past 10.8 s after resume.

Kodi's screenshot tool reads the guest front buffer. The initial chart markers read 54 in the control repeat and 55 in the experiment. All four post-seek and held images showed marker 216. The active decoded JPEG pixels agreed on all four captures, using the RGB region x=0…639, y=60…419 with Pillow 12.3.0. The first control post-seek image differed from its held image only in the top-left overlay within x=0…79, y=0…16. The held JPEG files on both arms were byte-identical. A pair of stills checks this seek point only. It cannot establish correctness of every movie frame or byte equality of the decoder's YUV output.

## Reproduce and audit

Use an isolated scratch disk, EEPROM, portable settings and a local-only test connection. The run used fresh copies of one starting overlay, XODK Dash and xemu SHA-256 `440b66ce03462360147333d5680f86934c8a8a4c177e656ed84233b7d87a02ad` with Pentium III plus emulated RDRAND. QMP verified the guest disk and 134,217,728 bytes. The harness verified the XBE and source by FTP readback. No special title relink was needed. Both arms used the unmodified probe XBEs, including the same instrumentation and trace ABI 36.

The [checker](audit.py) reads the diagnostic header, validates the expected A1/A2 tag, unpacks both fallback counters and checks every picture record. JPEG checks require Pillow. The 13-bit chart uses white squares at source x=106+26i, y=64, preceded by a white guard at x=80. The script compares active pixels separately from the overlay.

```sh
python audit.py Base eof base-eof.bin
python audit.py Free eof free-eof.bin
python audit.py Base stop base-stop.bin
python audit.py Free stop free-stop.bin --images paused.jpg seek.jpg held.jpg
```

The kit excludes emulator files, titles, raw traces, logs, media and credentials.
