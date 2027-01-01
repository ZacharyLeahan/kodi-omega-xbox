# Clean player interaction measurement

Verify the title and Big Buck Bunny Q3 against [the Release identities](../release/images.csv) and [input list](../vlc/inputs.csv). No counter build is required. Repeat once from disk and once on the LAN. Record a 42 s Cam Link movie with HDMI audio via the Windows companion. Use direct S3 for controller actions. The first two minutes of a movie cannot validate seeks into the end credits.

* Use one host monotonic timebase for commands and capture. Keep a sidecar with extension `.actions`. Record `file` (LB3, NB3, LB5 or NB5), `source_sha256`, `xbe`, `camera` (success), `capture` (MP4 SHA-256), `sample` (ordered triples of zero-based sample number, showinfo PTS in seconds, host receipt time in seconds) and `events` (ordered triples of action, host request time, host acknowledgement). Use passthrough timing with showinfo before encoding. Keep the original recording and receipt private.
* After 100 capture samples, Open. Wait 3.4 s. Seek forward to 68%, then back to 13%, observing 2.6 s after each. Pause 1.6 s and resume 2.4 s, then Stop. Confirm expected state separately after each interval, including idle at 2.3 s after Stop. Repeat in the same player with 88% and 28%. Record the second idle state and available memory.
* Use [digit recognition](README.md) on the unmodified film's own labels. Run `python -B test-onsets.py`, then `python -B onsets.py LABELS DISK.mp4 LAN.mp4 --out NEW.csv` with PyAV available. The parser checks recording identity, presentation timing against the encoded file, and source identity. Check the receipt's XBE separately.

## Interpretation

An acknowledged request is insufficient. Require the target within two source pictures, then advancing labels for approximately one second. For Resume, look for the next four labels after the confirmed hold. A held state requires at least 30 readable samples of one label in the last 800 ms. A Stop can only demonstrate label loss here. Verify return to idle independently. A failed reading is unresolved, never a zero latency.

Host observations include command processing, HDMI input delay and delivery of the sample to the capture process. They are upper bounds for seeing a new picture under this setup. The reader tolerates short gaps when proving progress. Use [the full-film interval check](README.md) and [sound procedure](clock.md) separately. This test alone cannot certify frame completeness or A/V sync.
