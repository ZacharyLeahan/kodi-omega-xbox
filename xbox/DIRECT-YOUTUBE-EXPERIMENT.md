# Direct YouTube playback experiment

Local diagnostic branch only. The Watch button on this branch runs a single public clip test in place of the Invidious menu. Keep this branch out of releases. No Python, local media service or credentials are used.

[FourthTube at 347690c](https://github.com/erievs/FourthTube/blob/347690c7e32d5da364b1b363f22ae36932b7f81b/source/youtube_parser/video.cpp) checks for progressive format 18 and separate audio and video streams. That GPL-3.0 project is a reference. The original probe read a normal public watch page. The new experiment below uses a player profile from FourthTube. The public [YouTube player API](https://developers.google.com/youtube/iframe_api_reference) requires an embedded player. Check [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies) before any shipping integration.

## Original combined MP4 test

- Use XODK 0.1.16-BETA with FFmpeg, 128 MiB xemu, working DNS and the CA bundle. XBE SHA-256 0fac9c81ad7ec6e3e819c77fd59672bcdae2525eb085232fe65396f166103608.
- From the empty Watch shelf, choose YouTube. The test asks for [Me at the zoo](https://www.youtube.com/watch?v=jNQXAC9IVRw) and requires a direct HTTPS Google video MP4 URL. This short-clip diagnostic buffers up to 4 MiB before using the existing player. It does not implement general streaming.
- All six launches failed before loading the watch page because the SDK could not initialize TLS randomness. The separate Insignia activity control also failed on the last boot. No TLS checks were disabled.
- In a separate PC check, the desktop page returned adaptive formats without individual URLs. The mobile page listed a progressive H.264/AAC MP4, 240p at 15 fps. An ordinary request and a byte range request for the unmodified URL each returned HTTP 403 with zero bytes. The cause is unknown.

## Retest with host entropy in xemu

The [isolated HTTPS test](xodk/tests/https/README.md) verified a YouTube GET with no saved seed. On two fresh starts of Omega with the same adapter, Insignia reported three active titles from the 19 test entries. Watch loaded the mobile page and reached the format 18 media URL. Both media requests returned HTTP 403, also seen on the PC. The cause of the refusal is still unknown.

## Direct split-track playback

On the local experiment branch, open **Watch** on the empty shelf and select **YouTube**. This invokes a single hard-coded [public speech clip](https://www.youtube.com/watch?v=jNQXAC9IVRw). It requires a working Internet connection and the [xemu entropy build and CPU option](xodk/tests/https/README.md). Do not deploy this emulator build to hardware.

[FourthTube's parser](https://github.com/erievs/FourthTube/blob/347690c7e32d5da364b1b363f22ae36932b7f81b/source/youtube_parser/video.cpp#L602-L669) uses a player POST with a selectable client profile. Its [network reader](https://github.com/erievs/FourthTube/blob/347690c7e32d5da364b1b363f22ae36932b7f81b/source/network_decoder/network_downloader.cpp#L307-L365) reads ranges and flags a failed on-demand HTTP response as an error. It does not repair a 403. That GPL-3.0 project informed the request and format choices. The Xbox implementation was written independently.

- The [C++ test](xodk/application/addons/YouTubeProbe.h) requests the IOS_PRODUCER profile from the undocumented player endpoint with the Kodi-Xbox-Omega user agent. No API key, sign-in, device IDs, cookies or signature transformations. This dependency may change or stop working.
- On this clip, the original watch page's combined format 18 returned HTTP 403. The new response supplied separate H.264 format 133 (320 x 240 at 15 fps) and AAC format 140. Exact HTTPS range requests to the supplied Google video URLs returned 206. The reason for the original 403 remains unknown.
- Omega buffers both tracks, capped at 3 MiB of video and 1 MiB of audio, checks the expected layouts and writes one temporary MP4 to Z: before calling the existing player. The file is replaced each run. The [sample interleaver](xodk/application/addons/YouTubeFragments.h) builds regular MP4 tables without re-encoding. Keeping entire fragments together initially produced about five seconds of black video while audio played. Sorting individual samples by decode time fixed that and required no change to the player.
- This tests a specific pair of track layouts under 30 seconds. It does not implement general YouTube browsing, long-form streaming, live streams or account support. Physical hardware, seeking and distribution requirements remain unverified.

### Verification

XODK v0.1.16-BETA, xemu 0.8.140, 128 MiB, XBE SHA-256 `423e812c7f6259b4835206863a16184b5c6679e8859343affd4c0d2814d2159d`. The emulator fetched both tracks directly on selection. No host resolver, Invidious server, media relay or prerecorded input was used. The host automated controller actions and recorded the xemu window and its process audio.

In the first final-build capture, Select was sent at 4.11 seconds. The picture appeared at 6.20 seconds and the first audible signal around 6.50 seconds. The player clock advanced through 19.06 seconds. No freeze of at least 0.3 seconds was detected during motion. The last frame held for about four seconds before Watch returned. The local proof recording is 31.83 seconds long at 30 capture fps and includes normalized xemu audio. The capture rate is independent of source fps. A second selection in the same session also played through 19.06 seconds and returned to Watch. The final frame held again for about four seconds.

Run the [synthetic host test](xodk/application/addons/tests/YouTubeFragmentsTest.cpp) with a C++20 compiler. It checks sample order, keyframes, track IDs, file offsets, truncation and invalid sample counts.

```sh
c++ -std=c++20 -Wall -Wextra -Werror xbox/xodk/application/addons/tests/YouTubeFragmentsTest.cpp -o xbox/build/check-fragments
xbox/build/check-fragments
```
