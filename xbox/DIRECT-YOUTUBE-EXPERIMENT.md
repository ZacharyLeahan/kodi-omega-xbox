# Direct YouTube playback experiment

Local diagnostic branch only. The Watch button on this branch runs a single public clip test in place of the Invidious menu. Keep this branch out of releases. No Python, local media service or credentials are used.

[FourthTube at 347690c](https://github.com/erievs/FourthTube/blob/347690c7e32d5da364b1b363f22ae36932b7f81b/source/youtube_parser/video.cpp) checks for progressive format 18 and separate audio and video streams. That GPL-3.0 project is a reference. This independent probe reads a normal public watch page. It does not use FourthTube's client identities, implement its undocumented API requests or alter signed URLs. The public [YouTube player API](https://developers.google.com/youtube/iframe_api_reference) requires an embedded player. Check [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies) before any shipping integration.

## Test

- Use XODK 0.1.16-BETA with FFmpeg, 128 MiB xemu, working DNS and the CA bundle. XBE SHA-256 0fac9c81ad7ec6e3e819c77fd59672bcdae2525eb085232fe65396f166103608.
- From the empty Watch shelf, choose YouTube. The test asks for [Me at the zoo](https://www.youtube.com/watch?v=jNQXAC9IVRw) and requires a direct HTTPS Google video MP4 URL. This short-clip diagnostic buffers up to 4 MiB before using the existing player. It does not implement general streaming.
- All six launches failed before loading the watch page because the SDK could not initialize TLS randomness. The separate Insignia activity control also failed on the last boot. No TLS checks were disabled.
- In a separate PC check, the desktop page returned adaptive formats without individual URLs. The mobile page listed a progressive H.264/AAC MP4, 240p at 15 fps. An ordinary request and a byte range request for the unmodified URL each returned HTTP 403 with zero bytes. The cause is unknown.

## Retest with host entropy in xemu

The [isolated HTTPS test](xodk/tests/https/README.md) verified a YouTube GET with no saved seed. On two fresh starts of Omega with the same adapter, Insignia reported three active titles from the 19 test entries. Watch loaded the mobile page and reached the format 18 media URL. Both media requests returned HTTP 403, also seen on the PC. The cause of the refusal is still unknown.

Playback still requires an authorized media response and visible video in the Xbox player without a proxy or local substitute.
