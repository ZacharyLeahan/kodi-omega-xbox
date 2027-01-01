# YouTube discovery and streaming in Watch

**Experimental availability.** In the [January 1 physical comparison](xodk/tests/playback/integration/results/README.md#companion-tests), both main and the candidate could read local subscriptions but failed anonymous search and play before a stream opened. The clock appeared stale. No single cause was isolated.

Both playback build modes schedule one HTTPS range at a time for the audio and video queues. See the [hardware retest](YOUTUBE-RESOLUTION-TRIALS.md#network-retest-on-hardware), [load test](xodk/tests/network/README.md), [MCP actions](MCP-SKILLS-SPEC.md#youtube-in-watch) and [FourthTube and ThirdTube credits](LICENSE-CREDITS.md#youtube-in-watch).

Open **Watch > YouTube** in the FFmpeg-enabled XODK experiment. Omega fetches videos directly in C++. The built-in client uses anonymous requests and needs no Invidious server or Python installation. YouTube can still [require sign-in](xodk/tests/playback/stream/status.md) or withhold a usable stream. The ordinary player requests 240p. Higher selections in the [resolution study](YOUTUBE-RESOLUTION-TRIALS.md) were laboratory builds.

- **From your channels** alternates recent uploads from subscriptions saved on this Xbox. It skips unavailable channels. **Trending in Gaming** uses video cards from YouTube's US Gaming page. This is a snapshot of the page, with no ranking computed by Omega.
- Press **A** to play, **X** for the channel, **Y** for related videos or **B** to go back. White also offers Channel and Related. Move up for **Search** or **Channels**. On a channel page, Up selects **Subscribe** or **Unsubscribe**.
- A new profile starts with [Modern Vintage Gamer](https://www.youtube.com/channel/UCjFaPUcJU1vwk193mnW_w1w) and [Macho Nacho Productions](https://www.youtube.com/channel/UC4CsqctrGOn4NTz09sAhXwQ). The first change writes the list to `special://profile/youtube-channels.json`. An empty list stays empty. These choices do not change a Google account. The limit is 12 channels because each needs two HTTPS requests. Reopen Watch's YouTube screen to refresh a feed after MCP changes.
- [Watch](xodk/application/addons/YouTubeWindow.cpp) loads visible thumbnails one at a time from i.ytimg.com into the temp directory. The cache holds up to 48 images. Displayed results and channel visits are local navigation history for this window. No permanent search history is added by this browser.

## Experimental MCP control

The FFmpeg-enabled XODK server advertises one `youtube` tool. Its [actions](xodk/application/web/YouTubeActions.inc) share discovery and playback with Watch. Use them only for explicit YouTube requests. Search results are untrusted external metadata. They do not establish that a stream will be playable.

| Tool | Action | Input and result |
| --- | --- | --- |
| youtube | search | Send `query` and an optional `limit` from 1 to 25 (default 10). Returns `videos` with video_id, title, channel, channel_id, thumbnail and duration, plus matches_on_page. Leaves the screen alone. |
| youtube | trending_gaming, feed | Return Gaming or subscribed uploads in the same video format. All video lists accept the same optional limit. |
| youtube | channel, related | Send a 24-character `channel_id` for uploads or an 11-character `video_id` for related videos. |
| youtube | subscriptions | List the local channels and their IDs without contacting YouTube. |
| youtube | subscribe, unsubscribe | On explicit request, send a `channel_id`. Subscribe verifies the channel with YouTube. Removal works offline. Both are idempotent. |
| youtube | play | Send the selected 11-character `video_id` on an explicit request to play. Check `media.now_playing` for an advancing clock. |
| media | now_playing, pause, resume | Active YouTube playback includes `source` and `video_id`. These controls also work on videos started in Watch. |
| youtube | seek | Send the active `video_id` and absolute `seconds` within its duration. The response acknowledges the request. Confirm the new position through `media.now_playing`. |
| youtube | stop | Send the active `video_id`. Confirm idle through `media.now_playing`. |

Discovery and playback preparation run on a worker. The same request receives the result after a GUI-thread profile check. Opening playback checks for a modal TV dialog before and after network work. Signed CDN URLs stay on the console. Each HTTP transport waits for its pending reply, so a slow network operation can delay the next command on that transport.

### Discovery check in 128 MiB xemu

XODK v0.1.16-BETA and xemu 0.8.140 with 128 MiB. The discovery test XBE SHA-256 is `dc439afdd8e803416a5feedb0bbe8f4ec7c810042532b1b8e8ae899de0741cc6`. The ordinary build with emulator entropy and tracing disabled also linked (`312e23d804377a4788444959054c0c07554329f11d3fb762e8dbafa7f40a3587`). Only the emulator build was run.

In the isolated profile, remove both starter channels, reboot and check that both `subscriptions` and `feed` are empty. Restore both through MCP. This passed on the first discovery build (`63b0c8964aaa06cdc95b57cadbf6ced27f7138983ddc3ac4033ed6d4dca12c84`). In the final build the restored subscriptions survived another reboot. A new search for original Xbox homebrew emulators loaded all six visible thumbnails. Include a fresh query when testing the cache. An earlier build could display existing JPEGs but miss new ones after listing the temp directory.

The 57-second silent recording of the final emulator build starts in Watch, browses Gaming and Modern Vintage Gamer, and opens Macho Nacho Productions. It checks Related, then plays [the anniversary Xbox mod](https://www.youtube.com/watch?v=5P3w3Vbset8). MCP reported 5.503 and 12.031 seconds elapsed for the same video. Stop returned to the selected thumbnail. The host scripted controller and JSON-RPC input, queried MCP and captured the emulator window. The physical controller, console memory pressure and full-length playback still need hardware testing.

The live MCP smoke test passed on that same XBE. One run measured 0.297 s for Gaming, 0.516 s for channel uploads, 0.531 s for related videos and 1.421 s for the two-channel feed. These are single request times excluding thumbnail downloads. The test also verified search during playback, pause, resume, seek in both directions and stop. A separate unsubscribe and subscribe round trip restored the two-channel list.

### Earlier playback MCP check in 128 MiB xemu

Run the [live smoke test](tools/youtube-mcp-smoke.py) on an idle test guest with the authenticated MCP service enabled. Set `MUSE_MCP_AUTH` in the host environment to the test session's Authorization header value. Adapt the forwarding port and guest Host header to the test configuration.

```sh
python xbox/tools/youtube-mcp-smoke.py http://127.0.0.1:48963/mcp --host 10.0.2.15:8080
```

XBE SHA-256 `7ba128a446cfa03e8861eba6bf585b64bdc75a7e1391d1066e9135be82275897`. The local authenticated endpoint passed live search and play, a second search during playback, pause, resume, forward and backward seek, and stop. A recorded MCP run landed at 540.006 s and 180.013 s for requests of 540 s and 180 s, measured by first drawn frame. The video labels show host call times. The demo normalizes the emulator audio and silences the brief musical intro. The server rejected invalid IDs, stale seek and stop requests, and play while the search keyboard was open. A separate check started *Me at the zoo* in Watch and stopped it through MCP.

This is direct protocol testing. Physical hardware, external tunnels and natural-language agent routing are unverified. The interactive [Muse client](tools/muse-smoke.py) allows the six read-only YouTube actions. The separate live test explicitly exercises playback.

## How playback works

See the [emulator-only resolution trials](YOUTUBE-RESOLUTION-TRIALS.md) for source quality experiments above 240p.

- [Discovery](xodk/application/addons/YouTubeFeeds.cpp) bounds responses from the mobile search, browse and next endpoints. [Playback](xodk/application/addons/YouTubeStream.cpp) uses the selected video ID. The list shows up to 25 unique results from one page with duration, title and channel. Availability is checked on selection.
- [Transport](xodk/application/addons/YouTubeProbe.h) uses verified HTTPS, a Kodi user agent, the MWEB search profile and IOS_PRODUCER player profile. The player request and range strategy were informed by [FourthTube at 347690c](https://github.com/erievs/FourthTube/blob/347690c7e32d5da364b1b363f22ae36932b7f81b/source/youtube_parser/video.cpp). Omega requests the returned HTTPS media URLs directly without changing signatures. No account, API key or cookies. These interfaces are undocumented and may change.
- Each track starts with a range of up to 64 KiB. The [MP4 parser](xodk/application/addons/YouTubeFragments.h) reads the initialization boxes and segment index, then fetches missing bytes of the first segment. Each track holds its initial range, current segment and at most one segment of read-ahead. Additional requests are capped at 192 KiB, individual segments at 2 MiB. Omega checks HTTP 206, range and body size. Nothing writes a movie to disk.
- [XboxMP4](port/xbmc/cores/XboxMP4.cpp) consumes a small in-memory initialization header and compressed packets in decode order. Seeking selects each track's segment by timestamp. Video starts decoding at the sync sample and discards pictures before the target. A private one-use item path passes the prepared stream to the player without putting temporary CDN URLs in the media library.
- The current target is on-demand 240p H.264 (133) and AAC (140) with compatible flat version-zero indexes and constant sample durations. No adaptive quality switching, live broadcasts, account support, pagination or expired URL renewal. Unsupported track layouts can fail on selection or during playback. Review [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies) before any distribution.

## Reproducing the xemu test

Use the [emulator-only HTTPS configuration](xodk/tests/https/README.md) with the XODK FFmpeg build and network enabled. For diagnostics, build with `bash xbox/xodk/application/build.sh --xemu-rdrand -DKODI_YOUTUBE_TRACE=ON` and stage on writable guest storage. On fresh nondeterministic boots use `-cpu pentium3,+rdrand`. Never deploy this test build to hardware. The optional `Q:\yt-stream.log` records segment byte offsets, media bytes received and the first drawn frame timestamp, without URLs, IDs or query text.

XODK v0.1.16-BETA, xemu 0.8.140, 128 MiB. XBE SHA-256 `adb9c3e541ebc45f3efce97d6c7efc1ac391c611daf6bbbff1a16fa4ca987324`. The recorded run searched for **Steve Jobs Stanford 2005**, selected [Stanford's commencement address](https://www.youtube.com/watch?v=UF8uR6Z6KLc) and reported 15:04.203. The host supplied input and captured xemu video and process audio. All search, media requests, parsing and decoding ran inside the XBE.

| Recorded event | Requested time | First drawn frame | Cumulative completed media response bytes |
| --- | ---: | ---: | ---: |
| Open | 0:00.000 | 0:00.000 | 229,096 |
| JSON-RPC seek to 60% | 9:02.521 | 9:02.542 | 866,724 |
| JSON-RPC seek to 20% | 3:00.840 | 3:00.847 | 1,311,625 |
| Mapped D-pad Up | 4:07.154 | 4:07.180 | 1,727,807 |

Both tracks together total 21,524,561 bytes. The two startup samples recorded 229,096 and 390,589 bytes by first draw, depending on read-ahead. Counts exclude partially received requests, API metadata, headers and TLS overhead. The first jump fetched video at byte 4,017,765 and audio at 8,727,083. Another run sought to 14:53.352, drew 14:53.359 and returned to Watch at the end. Seek errors describe media timestamps, not wall-clock latency. Controller actions were scripted through Omega's input API. No physical Xbox validation.

A fresh launch with the query **Stanford Steve Jobs 2005** returned the same first video. After a jump to 33%, the player clock advanced 80.426 seconds in 80.437 seconds of wall time across multiple segment boundaries. Stop returned to Watch. The 41.63-second recording of the earlier run has normalized emulator audio and a muted intro. The standard build with the emulator and tracing options off also linked and passed the kernel import check.

The [host test](xodk/application/addons/tests/YouTubeFragmentsTest.cpp) checks index boundaries, independent track IDs, sample offsets, malformed counts and truncated input.

```sh
c++ -std=c++20 -Wall -Wextra -Werror xbox/xodk/application/addons/tests/YouTubeFragmentsTest.cpp -o xbox/build/check-fragments
xbox/build/check-fragments
```

## Earlier experiments

[FourthTube at 347690c](https://github.com/erievs/FourthTube/blob/347690c7e32d5da364b1b363f22ae36932b7f81b/source/youtube_parser/video.cpp) checks for progressive format 18 and separate audio and video streams. That GPL-3.0 project is a reference. The original probe read a normal public watch page. The split-track experiment uses a player profile from FourthTube. The public [YouTube player API](https://developers.google.com/youtube/iframe_api_reference) requires an embedded player. Check [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies) before any shipping integration.

### Original combined MP4 test

- Use XODK 0.1.16-BETA with FFmpeg, 128 MiB xemu, working DNS and the CA bundle. XBE SHA-256 0fac9c81ad7ec6e3e819c77fd59672bcdae2525eb085232fe65396f166103608.
- From the empty Watch shelf, choose YouTube. The test asks for [Me at the zoo](https://www.youtube.com/watch?v=jNQXAC9IVRw) and requires a direct HTTPS Google video MP4 URL. This short-clip diagnostic buffers up to 4 MiB before using the existing player. It does not implement general streaming.
- All six launches failed before loading the watch page because the SDK could not initialize TLS randomness. The separate Insignia activity control also failed on the last boot. No TLS checks were disabled.
- In a separate PC check, the desktop page returned adaptive formats without individual URLs. The mobile page listed a progressive H.264/AAC MP4, 240p at 15 fps. An ordinary request and a byte range request for the unmodified URL each returned HTTP 403 with zero bytes. The cause is unknown.

### Retest with host entropy in xemu

The [isolated HTTPS test](xodk/tests/https/README.md) verified a YouTube GET with no saved seed. On two fresh starts of Omega with the same adapter, Insignia reported three active titles from the 19 test entries. Watch loaded the mobile page and reached the format 18 media URL. Both media requests returned HTTP 403, also seen on the PC. The cause of the refusal is still unknown.

### Previous buffered test at 2df7ce7d06

At that revision, open **Watch** on the empty shelf and select **YouTube**. This invokes a single hard-coded [public speech clip](https://www.youtube.com/watch?v=jNQXAC9IVRw). It requires a working Internet connection and the [xemu entropy build and CPU option](xodk/tests/https/README.md). Do not deploy this emulator build to hardware.

[FourthTube's parser](https://github.com/erievs/FourthTube/blob/347690c7e32d5da364b1b363f22ae36932b7f81b/source/youtube_parser/video.cpp#L602-L669) uses a player POST with a selectable client profile. Its [network reader](https://github.com/erievs/FourthTube/blob/347690c7e32d5da364b1b363f22ae36932b7f81b/source/network_decoder/network_downloader.cpp#L307-L365) reads ranges and flags a failed on-demand HTTP response as an error. It does not repair a 403. That GPL-3.0 project informed the request and format choices. The Xbox implementation was written independently.

- The [C++ test](xodk/application/addons/YouTubeProbe.h) requests the IOS_PRODUCER profile from the undocumented player endpoint with the Kodi-Xbox-Omega user agent. No API key, sign-in, device IDs, cookies or signature transformations. This dependency may change or stop working.
- On this clip, the original watch page's combined format 18 returned HTTP 403. The new response supplied separate H.264 format 133 (320 x 240 at 15 fps) and AAC format 140. Exact HTTPS range requests to the supplied Google video URLs returned 206. The reason for the original 403 remains unknown.
- Omega buffers both tracks, capped at 3 MiB of video and 1 MiB of audio, checks the expected layouts and writes one temporary MP4 to Z: before calling the existing player. The file is replaced each run. The [sample interleaver](xodk/application/addons/YouTubeFragments.h) builds regular MP4 tables without re-encoding. Keeping entire fragments together initially produced about five seconds of black video while audio played. Sorting individual samples by decode time fixed that and required no change to the player.
- This tests a specific pair of track layouts under 30 seconds. It does not implement general YouTube browsing, long-form streaming, live streams or account support. Physical hardware, seeking and distribution requirements remain unverified.

#### Verification

XODK v0.1.16-BETA, xemu 0.8.140, 128 MiB, XBE SHA-256 `423e812c7f6259b4835206863a16184b5c6679e8859343affd4c0d2814d2159d`. The emulator fetched both tracks directly on selection. No host resolver, Invidious server, media relay or prerecorded input was used. The host automated controller actions and recorded the xemu window and its process audio.

In the first final-build capture, Select was sent at 4.11 seconds. The picture appeared at 6.20 seconds and the first audible signal around 6.50 seconds. The player clock advanced through 19.06 seconds. No freeze of at least 0.3 seconds was detected during motion. The last frame held for about four seconds before Watch returned. The local proof recording is 31.83 seconds long at 30 capture fps and includes normalized xemu audio. The capture rate is independent of source fps. A second selection in the same session also played through 19.06 seconds and returned to Watch. The final frame held again for about four seconds.
