# NV2A chroma prediction probe

This opt-in XODK hardware experiment tests a possible replacement for the 8-bit H.264 4:2:0 chroma motion prediction primitive. It renders to a separate framebuffer and leaves FFmpeg's decoded pictures unchanged. Use a disposable build tree and the 128 MiB hardware profile. The probe stalls rendering and allocates an extra 640x720 target and readback buffer. Exclude this run from playback benchmarks.

1. Prepare the [XODK application](../../../README.md#xodk-application) with the patched FFmpeg tree. Copy [ChromaProbe.inc](ChromaProbe.inc) and the patched FFmpeg libavcodec/xbox_h264_mmx.h into the staged xbmc/cores directory.
2. In the staged XboxMP4.cpp include the probe just before CXboxMP4::DrawPlanar, inside the XODK application guard. Place the following snippet immediately after the two plane-pointer and stride copies in the pending-picture branch.

```cpp
static unsigned frames{};
if (m_stream && m_pending->format == AV_PIX_FMT_YUV420P &&
    m_pending->width == 1280 && m_pending->height == 720 && ++frames == 15)
  ProbeChroma(picture.data[1], picture.linesize[1]);
```

3. Build with KODI_YOUTUBE_TRACE and KODI_YOUTUBE_HARDWARE_TEST enabled, KODI_XEMU_RDRAND disabled. Launch from an isolated writable directory. Play the [test video](https://www.youtube.com/watch?v=IAkj32VPcUE) in 720p fast mode. Recover Q:\yt-stream.log and use only the new lines. One probe runs per launch. Missing rows or GL errors invalidate the run. Restore the uninstrumented source before benchmarking.

The first three rows cover a crop of the real U plane, deterministic pseudorandom samples and a checkerboard. Each 8x8 tile uses one horizontal and vertical eighth-pixel phase. The reference rounds once after the two-dimensional weighted sum, as in FFmpeg's libavcodec/h264chroma_template.c. A set bit at y*8+x in the phase mask indicates at least one mismatch. The integer control is the top-left 8x8 tile. The us32 field includes 32 draw and synchronous readback cycles.

The four larger trials repeat hot checkerboard tiles for 7,200 predictions. Each trial covers as many samples as both chroma planes of one 720p picture. It measures GL immediate-mode submission through glFinish, BGRA readback and the patched MMX kernel separately in microseconds. The CPU reuses an 80x80 working area. Only the GPU writes a full framebuffer. This isolates the cost of this particular route, with the video worker still competing for CPU. It does not model a full decoder or every possible NV2A implementation.

Compare against the [physical results](../../../YOUTUBE-RESOLUTION-TRIALS.md#nv2a-and-h264-on-the-original-xbox).
