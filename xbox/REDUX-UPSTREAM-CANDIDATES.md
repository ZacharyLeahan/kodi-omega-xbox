# Local comparison and upstream review

January 1, 2027 · [#117](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/117) · [#121](https://github.com/ZacharyLeahan/kodi-omega-xbox/issues/121)

Zach approved a short disk comparison before release and the use of relevant improvements before freezing the comparison build. Keep this series distinct from the frozen candidate, the overnight queue and the historical Atlas. This review imports no third-party code.

## What the SDK review changes

* ReenigneArcher's [Sunshine-client draft #400](https://github.com/SunshineStream/Sunshine-client/pull/400/files) at `76ac243112a9cf3d7538babbcf566955dfb1ee97` uses eight-pixel MMX interleaving, non-temporal stores and an alignment check. [Omega's packer](port/xbmc/cores/XboxYuy2Pack.h) already interleaves eight pixels, restores MMX state and fences the stores. The XODK MP4 branch in [NXDKPlayer.cpp](port/xbmc/cores/NXDKPlayer.cpp) returns after DrawPlanar, before UploadYuy2. No expected benefit on this workload. MPEG-2 and MP4 contiguous allocations use 4096-byte alignment and 64-byte pitch rounding. The standalone SDL player takes the lock result directly. Check its alignment contract and add scalar fallback coverage before any misaligned store tests.
* The [Sunshine NXDK decoder](https://github.com/SunshineStream/Sunshine-client/blob/37603f1ebb/src/streaming/ffmpeg_stream_backend.cpp#L865-L875) sets one worker, requests low delay and skips loop filtering and non-reference inverse transforms. Those settings prioritize streaming latency and can change output quality. Keep them out of the equal-quality disk comparison. The GPL-3.0 client [migrated to XBDK](https://github.com/SunshineStream/Sunshine-client/pull/395).
* Reviewed XbFoundry/xbdk master `f080f1997d` and ReenigneArcher's merged [FFmpeg package](https://github.com/XbFoundry/xbdk/pull/7), [x87 tests](https://github.com/XbFoundry/xbdk/pull/28), [NXDK sync](https://github.com/XbFoundry/xbdk/pull/71), [framebuffer retention](https://github.com/XbFoundry/xbdk/pull/27) and [receive changes](https://github.com/XbFoundry/xbdk/pull/13). These target a different runtime or transport. Keep our pinned XODK playback objects. The first useful follow-up is a separate four-rounding-mode and control-word restoration probe. Check individual licenses before adapting anything.

## What Black measures in Redux

Pin [Antony and Team XBMC's Redux 4.0.0](https://github.com/antonic901/xbmc4xbox-redux/releases/tag/4.0.0) at tag commit `0f28f13d7d0414f38ff5b173f442b31de9d9511d`. This release uses Q-drive home and userdata. The newer source snapshot `8d587df1f0` uses a different profile location. The official Xodi.zip SHA-256 is `cfcedf20349d936441c584325ebf5f33222708c4d0acd1837db069b179f2a151`. The extracted default.xbe SHA-256 is `16393b9a536890a4dc535e486f8de1d61e30af096f46b8acd1e968d41c66fd31`.

The physical Black button opened CodecInfo. The overlay confirmed MPEG-4 1280×720 and 48 kHz stereo AAC. Several lines overlapped. These definitions come from the pinned release source. A field in source alone does not establish a legible value on hardware.

| Field | Interpretation and limits |
| --- | --- |
| [dcpu, acpu, vcpu](https://github.com/antonic901/xbmc4xbox-redux/blob/4.0.0/xbmc/threads/platform/win/ThreadImpl.cpp#L162-L199) | Thread kernel plus user time divided by elapsed time, refreshed after at least one second, reused between updates. No equivalent clean Omega thread measurement. |
| [vq, fr, drop](https://github.com/antonic901/xbmc4xbox-redux/blob/4.0.0/xbmc/cores/dvdplayer/DVDPlayerVideo.cpp#L1058-L1074) | Queue capped at 99 percent for display, stream frame rate, player drops reset at stream open. Use HDMI to count actually shown source pictures. |
| [aq](https://github.com/antonic901/xbmc4xbox-redux/blob/4.0.0/xbmc/cores/dvdplayer/DVDPlayerAudio.cpp#L657-L668) | Message queue level plus scaled audio cache time, capped at 99. Queue level can depend on bytes or timestamp span. Percent alone cannot give seconds. |
| [Bitrate](https://github.com/antonic901/xbmc4xbox-redux/blob/4.0.0/xbmc/utils/BitstreamStats.cpp) | Bits per elapsed second over at least two seconds, then restart accumulation. Video divides by 2^20, audio by 2^10. |
| [a/v, ad, cache](https://github.com/antonic901/xbmc4xbox-redux/blob/4.0.0/xbmc/cores/dvdplayer/DVDPlayer.cpp#L2329-L2362) | Audio minus video PTS in seconds when known, video delay, conditional cache statistics. Unknown PTS can read zero. No network comparisons. |
| Free memory, GUI FPS | No matched continuously sampled clean counter. Keep unavailable in this series. |

Candidate for follow-up with Redux maintainers: reproduce overlapping CodecInfo lines at 720p, check current issues and development builds, then offer a minimal layout fix if still present. Investigate frame scheduling and audio progression from matching diagnostics before attributing any drops to decoding.
