// SPDX-License-Identifier: GPL-2.0-or-later
#include "XboxMP4.h"
#ifdef KODI_XODK_PLAYER_PROBE
#include "XodkPlayer.h"
#define XboxPauseAudio SDL_PauseAudioDevice
#define XboxClearAudio SDL_ClearQueuedAudio
#define XboxQueuedBytes SDL_GetQueuedAudioSize
#else
#include "XboxYuy2.h"
#include "NXDKPlayer.h"
#include "cores/DataCacheCore.h"
#include "utils/log.h"
#endif
#include <algorithm>
#include <chrono>
#include <climits>
#include <cmath>
#ifndef KODI_XODK_PLAYER_PROBE
#include "XboxAudio.h"
#ifdef XODK
#include "platform/xbox/XboxMemoryBudget.h"
#ifdef KODI_XODK_PLAYBACK
#include "threads/Event.h"
#include <atomic>
#endif
#endif
#ifndef XODK
#include <pbkit/pbkit.h>
#include <pbgl.h>
#endif
#endif
extern "C" {
#include <libavcodec/avcodec.h>
#include <libavformat/avformat.h>
#ifndef KODI_XODK_PLAYER_PROBE
#include <libswscale/swscale.h>
#endif
}

#include "XboxFFmpegIO.h"
using namespace XboxFFmpeg;
#ifdef KODI_XODK_PLAYBACK
#include <xodk/runtime/memory.hpp>
namespace
{
using Disk = DiskAhead<XFILE::CFile>;
int ReadDisk(void* opaque, uint8_t* data, int size)
{
  const auto n = static_cast<Disk*>(opaque)->Read(data, size);
  return n > 0 ? n : n == 0 ? AVERROR_EOF : AVERROR(EIO);
}
int64_t SeekDisk(void* opaque, int64_t offset, int whence)
{
  auto& disk = *static_cast<Disk*>(opaque);
  whence &= ~AVSEEK_FORCE;
  if (whence == AVSEEK_SIZE)
    return disk.Size();
  auto pos = disk.Seek(offset, whence);
  return pos < 0 ? AVERROR(EIO) : pos;
}
} // namespace
#endif

#ifdef KODI_XODK_APPLICATION
#include "YouTubeStream.h"
#include <cstring>
namespace
{
int ReadHeader(void* opaque, uint8_t* data, int size)
{
  auto& stream = *static_cast<KODI::Xbox::YouTube::Stream*>(opaque);
  const auto& header = stream.Header();
  const auto count = std::min<size_t>(size, header.size() - stream.position);
  if (!count)
    return AVERROR_EOF;
  std::memcpy(data, header.data() + stream.position, count);
  stream.position += count;
  return static_cast<int>(count);
}
} // namespace
#endif

#ifdef KODI_XODK_PLAYBACK

#include "XboxCadence.h"

#include <thread>

#include <xodk/graphics/gpu.hpp>
#include <xodk/graphics/video.h>

namespace
{
// The single fullscreen player owns the timeline. Its worker sets an epoch
// while holding the frame lock. The GUI thread consumes it under the same lock.
// Neither the idle hint nor the swap gate requires that lock.
OmegaCadence::Timeline displayClock;
std::atomic<unsigned> prepareAt{0}, swapAt{0};
unsigned selectedEdge{};
unsigned displayBlank()
{
  return xodk::graphics::gpu::GetVerticalBlankCount();
}
void clearDisplayClock()
{
  displayClock = {};
  selectedEdge = 0;
  prepareAt.store(0);
  swapAt.store(0);
}
} // namespace

// This runs in PresentRenderImpl, after the picture lock has been released.
// The draw can start two edges early. Let the GPU submit at the edge before
// the target. Never wait on the GPU's unbounded VBlank event or spin.
extern "C" void OmegaBeforeVideoSwap(bool rendered)
{
  const auto target = swapAt.exchange(0);
  if (!rendered || !target)
    return;
  const unsigned prior = target - 1;
  if (OmegaCadence::delta(prior, displayBlank()) != 1)
    return;
  using namespace std::chrono;
  const auto until = steady_clock::now() + milliseconds(22);
  do
  {
    std::this_thread::sleep_for(milliseconds(1));
  } while (OmegaCadence::delta(prior, displayBlank()) == 1 && steady_clock::now() < until);
}

namespace
{
// A scheduling hint for the single fullscreen video layer. The decoder and
// renderer still transfer picture ownership exclusively under m_frameLock.
std::atomic<bool> planarIdle{false};
std::atomic<unsigned> nextDue{0};
unsigned TickMs()
{
  return unsigned(std::chrono::duration_cast<std::chrono::milliseconds>(
                      std::chrono::steady_clock::now().time_since_epoch())
                      .count());
}
CEvent& PictureReady()
{
  static CEvent ready;
  return ready;
}

void WakePresentation()
{
  prepareAt.store(0);
  nextDue.store(0);
  if (planarIdle.exchange(false))
    PictureReady().Set();
}
} // namespace

void CXboxMP4::WaitForMpeg(double seconds)
{
  const unsigned delay = unsigned(std::clamp((seconds - 0.006) * 1000.0, 0., 42.));
  nextDue.store(delay ? TickMs() + delay : 0);
}

bool CXboxMP4::WaitWhileIdle()
{
  const auto edge = prepareAt.load();
  if (edge)
  {
    const auto left = OmegaCadence::delta(edge, displayBlank());
    if (left <= 0 || left > 6)
      return false;
    PictureReady().Wait(std::chrono::milliseconds(left > 1 ? 10 : 3));
    return prepareAt.load() == edge && OmegaCadence::delta(edge, displayBlank()) > 0;
  }
  const unsigned deadline = nextDue.load();
  if (deadline)
  {
    const int remaining = int(deadline - TickMs());
    if (remaining <= 1 || remaining > 45)
      return false;
    PictureReady().Wait(std::chrono::milliseconds(std::min(remaining, 12)));
    return int(deadline - TickMs()) > 1 && nextDue.load() == deadline;
  }
  if (!planarIdle.load())
    return false;
  // No frame lock here. Bound the wait so the next input pass stays responsive.
  return !PictureReady().Wait(std::chrono::milliseconds(12)) && planarIdle.load();
}

// XODK decoder surfaces. The bank owns memory, each CPU and GPU reader owns a reference.
// Single decoder owner, one renderer. No dependency on FFmpeg's optional pool locks.
#include <cstring>
#include <new>

#include <xodk/graphics/gpu.hpp>
#include <xodk/runtime/memory.hpp>

struct XboxSurfaceLayout
{
  int pitch[3]{}, rows[3]{};
  size_t offset[3]{}, bytes{};
  bool Init(AVCodecContext* c, const AVFrame* f)
  {
    if (f->format != AV_PIX_FMT_YUV420P || c->pix_fmt != f->format || f->width < 1 ||
        f->width > 1280 || f->height < 1 || f->height > 736)
      return false;
    int w = f->width, h = f->height, required[AV_NUM_DATA_POINTERS]{};
    avcodec_align_dimensions2(c, &w, &h, required);
    if (w < f->width || h < f->height || w > 1280 || h > 800)
      return false;
    // Both chroma and luma pitches have to be multiples of 64 for NV2A.
    // Use an odd number of 64-byte chroma lines to avoid power-of-two cache aliasing.
    int chroma = (((w + 1) / 2 + 63) / 64 | 1) * 64;
    for (int i = 0; i < 3; ++i)
    {
      pitch[i] = i ? chroma : 2 * chroma;
      rows[i] = i ? (h + 1) / 2 : h;
      if (required[i] && pitch[i] % required[i])
        return false;
      // A guard row on each side in addition to FFmpeg's aligned dimensions.
      offset[i] = (bytes + pitch[i] + 127) & ~size_t(127);
      bytes = offset[i] + size_t(rows[i] + 1) * pitch[i];
    }
    return true;
  }
};

struct XboxDmaSlot
{
  // One bank ref and one per live AVBuffer (including all CPU and GPU AVBufferRefs).
  std::atomic<unsigned> refs{1};
  uint8_t* raw{};
  size_t bytes{};
  void Release()
  {
    if (refs.fetch_sub(1, std::memory_order_acq_rel) == 1)
    {
      xodk::runtime::memory::FreeContiguous(raw);
      delete this;
    }
  }
  static void Retire(void* user, uint8_t*) { static_cast<XboxDmaSlot*>(user)->Release(); }
  AVBufferRef* TryAcquire()
  {
    unsigned idle = 1;
    if (!refs.compare_exchange_strong(idle, 2, std::memory_order_acq_rel))
      return nullptr;
    auto* b = av_buffer_create(raw, bytes, Retire, this, 0);
    if (!b)
      Release();
    return b;
  }
};

struct XboxSurfaceBank
{
  static constexpr unsigned MaxSlots = 24;
  static constexpr size_t DmaBudget = 20 * 1024 * 1024;
  XboxDmaSlot* slots[MaxSlots]{};
  std::atomic<unsigned> count{0};
  size_t committed{};
  bool exhausted{};
  ~XboxSurfaceBank()
  {
    for (unsigned i = 0; i < count.load(); ++i)
      slots[i]->Release();
  }
  AVBufferRef* Acquire(size_t bytes)
  {
    using namespace xodk::runtime::memory;
    const unsigned n = count.load(std::memory_order_relaxed);
    for (unsigned i = 0; i < n; ++i)
      if (slots[i]->bytes == bytes)
        if (auto* b = slots[i]->TryAcquire())
          return b;
    const size_t allocation = (bytes + 4095) & ~size_t(4095);
    if (exhausted || n >= MaxSlots || committed + allocation > DmaBudget ||
        GetAvailableMemoryBytes() < allocation + 12 * 1024 * 1024)
      return nullptr;
    auto* slot = new (std::nothrow) XboxDmaSlot;
    if (!slot)
      return nullptr;
    slot->raw = static_cast<uint8_t*>(
        AllocateContiguous(allocation, CacheMode::CACHED, 4096, GPU_ADDRESS_LIMIT));
    if (!slot->raw)
    {
      delete slot;
      exhausted = true;
      return nullptr;
    }
    slot->bytes = bytes;
    std::memset(slot->raw, 0, bytes);
    committed += allocation;
    slots[n] = slot;
    count.store(n + 1, std::memory_order_release);
    return slot->TryAcquire();
  }
  // Called only with a live frame reference under the player's frame lock.
  XboxDmaSlot* Match(const AVFrame* f) const
  {
    if (f->format != AV_PIX_FMT_YUV420P || !f->buf[0] || f->width < 1 || f->width > 1280 ||
        f->height < 1 || f->height > 720)
      return nullptr;
    auto* opaque = av_buffer_get_opaque(f->buf[0]);
    const unsigned n = count.load(std::memory_order_acquire);
    for (unsigned i = 0; i < n; ++i)
    {
      auto* slot = slots[i];
      if (opaque != slot || f->buf[0]->data != slot->raw || f->buf[0]->size != slot->bytes)
        continue;
      // Avoid subtracting unrelated pointers. Permit aligned crops only if the
      // actual last DMA row is inside this allocation.
      const uintptr_t base = reinterpret_cast<uintptr_t>(slot->raw);
      uintptr_t end = base;
      for (int p = 0; p < 3; ++p)
      {
        const uintptr_t addr = reinterpret_cast<uintptr_t>(f->data[p]);
        const int pitch = f->linesize[p];
        const int w = p ? (f->width + 1) / 2 : f->width;
        const int h = p ? (f->height + 1) / 2 : f->height;
        if (addr < end || (addr & 127) || addr - base > slot->bytes || pitch < w || pitch > 2048 ||
            (pitch & 63) || size_t(pitch) * h > slot->bytes - (addr - base))
          return nullptr;
        end = addr + size_t(pitch) * h;
      }
      return slot;
    }
    return nullptr;
  }
};

static int XboxGetSurface(AVCodecContext* c, AVFrame* f, int flags)
{
  XboxSurfaceLayout layout;
  if (!layout.Init(c, f))
    return avcodec_default_get_buffer2(c, f, flags);
  auto* bank = static_cast<XboxSurfaceBank*>(c->opaque);
  auto* b = bank->Acquire(layout.bytes);
  // Low contiguous RAM can run out well before ordinary RAM. Do not switch
  // reference strides if that happens. This fallback never reaches the binder.
  if (!b)
    b = av_buffer_allocz(layout.bytes + 127);
  if (!b)
    return AVERROR(ENOMEM);
  const size_t padding = (-reinterpret_cast<uintptr_t>(b->data)) & 127;
  f->buf[0] = b;
  for (int p = 0; p < 3; ++p)
  {
    f->data[p] = b->data + padding + layout.offset[p];
    f->linesize[p] = layout.pitch[p];
  }
  f->extended_data = f->data;
  return 0;
}

void CXboxMP4::ReleasePlanarTextures()
{
  // Fence every pending use before deleting borrowed texture objects, then
  // wait once for the newest fence, not once per set. Keep unconfirmed refs.
  const auto end = m_ring.Allocated() ? XboxVideoFence() : 0u;
  for (auto& view : m_ring.sets)
    view.texture.Release();
  m_planar.Release();
  m_displayDirect = false;
  const bool drained = end && xodk::graphics::gpu::WaitForFence(end, 2000);
  for (auto& view : m_ring.sets)
  {
    if (view.held && (drained || (view.fence && xodk::graphics::gpu::HasPassed(view.fence))))
    {
      av_buffer_unref(&view.held);
      view.fence = 0;
    }
    else if (view.held && end)
      view.fence = end;
  }
}
#endif

void CXboxMP4::ClearPictures()
{
  for (auto* frame : m_pictures) av_frame_free(&frame);
  m_pictures.clear();
}
CXboxMP4::~CXboxMP4()
{
#ifdef KODI_XODK_PLAYBACK
  clearDisplayClock();
  WakePresentation();
#endif
#ifndef XODK
  if (m_previousSwapInterval >= 0) pbgl_set_swap_interval(m_previousSwapInterval);
#endif
  ClearPictures();
#ifdef KODI_XODK_PLAYBACK
  for (auto* f : m_timed) av_frame_free(&f);
#endif
  av_frame_free(&m_pending);
#ifndef KODI_XODK_PLAYER_PROBE
  if (m_surface) MmFreeContiguousMemory(m_surface);
  sws_freeContext(m_scale);
#endif
  av_packet_free(&m_packet);
  av_frame_free(&m_frame);
  avcodec_free_context(&m_video);
#ifdef KODI_XODK_PLAYBACK
  for (auto& view : m_ring.sets)
  {
    if (!view.held)
      continue;
    if (!view.texture.Allocated() && view.fence && xodk::graphics::gpu::HasPassed(view.fence))
      av_buffer_unref(&view.held);
    else
      CLog::Log(LOGERROR, "MP4 GPU fence unconfirmed, quarantining a decoder surface");
  }
  delete m_bank;
#endif
  avcodec_free_context(&m_audio);
  avformat_close_input(&m_format);
  if (m_io) av_freep(&m_io->buffer);
  avio_context_free(&m_io);
#ifdef KODI_XODK_PLAYBACK
  m_disk.reset();
#endif
}

bool CXboxMP4::Open(const std::string& path, CXboxPlaybackHost& p, double& fps, bool videoOnly)
{
#ifdef KODI_XODK_PLAYER_PROBE
  const bool opened = p.m_file.Open(path);
#else
  // FFmpeg's AVIO buffer handles read-ahead. Send its 64-bit AVI index offsets
  // directly to the file backend, including offsets beyond 2 GiB.
#ifdef KODI_XODK_APPLICATION
  if (path.compare(0, 23, "http://youtube.invalid/") == 0)
  {
    m_stream = KODI::Xbox::YouTube::Acquire(path);
    if (!m_stream)
      return false;
  }
  const bool opened = m_stream || p.m_file.Open(path, XFILE::READ_NO_BUFFER);
#else
  const bool opened = p.m_file.Open(path, XFILE::READ_NO_BUFFER);
#endif
#endif
  if (!opened) { CLog::Log(LOGERROR, "MP4 could not open {}", path); return false; }
  m_format = avformat_alloc_context();
  m_packet = av_packet_alloc();
  m_frame = av_frame_alloc();
  if (!m_format || !m_packet || !m_frame) return false;
#ifdef KODI_XODK_PLAYBACK
  KODI::MEMORY::MemoryStatus budget{};
  KODI::MEMORY::GetMemoryStatus(&budget);
  m_expanded = KODI::MEMORY::TitleMemoryBudget(budget) >= 96u * 1024 * 1024;
  const auto bytes = m_stream ? int64_t(-1) : p.m_file.GetLength();
  // Keep HTTP and small or memory-constrained inputs on their existing paths.
  if (m_expanded && !m_stream && bytes >= 8 * 1024 * 1024 && path.size() > 3 && path[1] == ':' &&
      (path[2] == '\\' || path[2] == '/') &&
      xodk::runtime::memory::GetAvailableMemoryBytes() > 40u * 1024 * 1024 &&
      p.m_file.GetPosition() == 0)
  {
    try
    {
      m_disk = std::make_unique<Disk>(p.m_file, bytes);
    }
    catch (...)
    {
      m_disk.reset();
    }
  }
#else
  const auto bytes = p.m_file.GetLength();
#endif
  auto* buffer = static_cast<uint8_t*>(av_malloc(65536));
  if (!buffer) return false;
#ifdef KODI_XODK_APPLICATION
  if (m_stream)
    m_io = avio_alloc_context(buffer, 65536, 0, m_stream.get(), ReadHeader, nullptr, nullptr);
  else
#endif
#ifdef KODI_XODK_PLAYBACK
  if (m_disk)
    m_io = avio_alloc_context(buffer, 65536, 0, m_disk.get(), ReadDisk, nullptr, SeekDisk);
  else
#endif
    m_io = avio_alloc_context(buffer, 65536, 0, &p.m_file, Read, nullptr, Seek);
  if (!m_io) { av_free(buffer); return false; }
  m_format->pb = m_io;
  m_format->flags |= AVFMT_FLAG_CUSTOM_IO;
  CLog::Log(LOGDEBUG, "FFmpeg probing {} ({} bytes)", path, bytes);
  AVDictionary* options = nullptr;
#if defined(XODK) && !defined(KODI_XODK_PLAYER_PROBE)
  KODI::MEMORY::MemoryStatus memory{};
  KODI::MEMORY::GetMemoryStatus(&memory);
  // Long OpenDML indexes can occupy several MiB even on an expanded console.
  if (KODI::MEMORY::TitleMemoryBudget(memory) < 96 * 1024 * 1024 ||
      bytes > INT32_MAX)
    av_dict_set(&options, "compact_mp3_index", "1", 0);
#endif
  const int openStatus = avformat_open_input(&m_format, nullptr, nullptr, &options);
  av_dict_free(&options);
  if (openStatus < 0) { CLog::Log(LOGERROR, "MP4 demux open failed {}", openStatus); return false; }
  CLog::Log(LOGDEBUG, "FFmpeg opened {} streams", m_format->nb_streams);
  m_videoIndex = av_find_best_stream(m_format, AVMEDIA_TYPE_VIDEO, -1, -1, nullptr, 0);
  if (m_videoIndex < 0) { CLog::Log(LOGERROR, "MP4 missing video {}", m_videoIndex); return false; }
  AVStream* video = m_format->streams[m_videoIndex];
#ifdef KODI_XODK_APPLICATION
  m_videoTimeNum = video->time_base.num;
  m_videoTimeDen = video->time_base.den;
  if (m_stream)
  {
    if (m_videoIndex != 0 || m_format->nb_streams != 2 ||
        m_format->streams[1]->codecpar->codec_id != AV_CODEC_ID_AAC)
      return false;
    m_format->duration = std::llrint(m_stream->Duration() * AV_TIME_BASE);
    video->avg_frame_rate = av_d2q(m_stream->Fps(), 1000000);
  }
#endif
  CLog::Log(LOGDEBUG, "FFmpeg video seek index: {} entries", avformat_index_get_entries_count(video));
  // The MOV demuxer leaves MPEG-4 Part 2 dimensions to the decoder.
  // Probe the first packets before allocating the display surface.
  if ((!video->codecpar->width || !video->codecpar->height) &&
      avformat_find_stream_info(m_format, nullptr) < 0)
  {
    CLog::Log(LOGERROR, "FFmpeg could not probe the movie dimensions");
    return false;
  }
  const auto videoCodec = video->codecpar->codec_id;
  if ((videoCodec != AV_CODEC_ID_H264 && videoCodec != AV_CODEC_ID_MPEG4) ||
      !OpenDecoder(video, videoCodec, m_video)) {
    CLog::Log(LOGERROR, "FFmpeg video decoder unavailable for {}", avcodec_get_name(videoCodec));
    return false;
  }
  fps = av_q2d(video->avg_frame_rate);
  if (!(fps > 0) && video->duration > 0)
    fps = video->nb_frames / (video->duration * av_q2d(video->time_base));
  m_frameRate = fps;
  const auto sampleAspect = av_guess_sample_aspect_ratio(m_format, video, nullptr);
  if (sampleAspect.num > 0 && sampleAspect.den > 0)
    m_pixelAspect = static_cast<float>(av_q2d(sampleAspect));
#ifdef KODI_XODK_PLAYBACK
  if (m_expanded && (videoCodec == AV_CODEC_ID_H264 || videoCodec == AV_CODEC_ID_MPEG4) &&
      m_video->width > 0 && m_video->width <= 1280 && m_video->height > 0 &&
      m_video->height <= 720 && (m_video->codec->capabilities & AV_CODEC_CAP_DR1) &&
      !m_video->active_thread_type && !m_video->opaque &&
      m_video->get_buffer2 == avcodec_default_get_buffer2)
  {
    m_bank = new (std::nothrow) XboxSurfaceBank;
    if (m_bank)
    {
      m_video->opaque = m_bank;
      m_video->get_buffer2 = XboxGetSurface;
    }
  }
#endif
  p.m_width = m_video->width;
  p.m_height = m_video->height;
  p.m_duration = m_format->duration > 0 ? static_cast<double>(m_format->duration) / AV_TIME_BASE :
                  video->duration * av_q2d(video->time_base);
  CLog::Log(LOGINFO, "MP4 header {}x{} fps={} duration={}", p.m_width, p.m_height, fps, p.m_duration);
  if (p.m_width <= 0 || p.m_width > 1280 || p.m_height <= 0 || p.m_height > 720 ||
      !std::isfinite(fps) || fps <= 0 || fps > 60 || p.m_duration <= 0) return false;
#ifndef XODK
  // NV2A's packed YUV sampler uses limited-range BT.601. Other encodings
  // use the RGB conversion path.
  const auto matrix = m_video->colorspace;
  if (!(p.m_width & 1) && m_video->color_range != AVCOL_RANGE_JPEG &&
      (matrix == AVCOL_SPC_UNSPECIFIED || matrix == AVCOL_SPC_BT470BG || matrix == AVCOL_SPC_SMPTE170M))
  {
    m_width = p.m_width;
    m_height = p.m_height;
    m_pitch = (2 * m_width + 63) & ~63u;
    m_surface = static_cast<unsigned char*>(MmAllocateContiguousMemoryEx(
        m_pitch * m_height, 0, 0x03ffffff, 4096, PAGE_READWRITE | PAGE_WRITECOMBINE));
  }
  CLog::Log(LOGINFO, "MP4 texture path: {}", UsesYuy2() ? "NV2A YUY2" : "RGB");
#endif
  m_audioIndex = videoOnly ? -1 : av_find_best_stream(m_format, AVMEDIA_TYPE_AUDIO, -1, -1, nullptr, 0);
#ifdef KODI_XODK_APPLICATION
  if (m_stream && m_audioIndex != 1)
    return false;
#endif
  if (m_audioIndex >= 0) {
    auto* stream = m_format->streams[m_audioIndex];
    const auto audioCodec = stream->codecpar->codec_id;
    if ((audioCodec != AV_CODEC_ID_AAC && audioCodec != AV_CODEC_ID_MP3) ||
        !OpenDecoder(stream, audioCodec, m_audio) ||
        m_audio->ch_layout.nb_channels < 1 || m_audio->ch_layout.nb_channels > 2 ||
        m_audio->sample_rate <= 0) {
      CLog::Log(LOGERROR, "Unsupported FFmpeg audio format for {}", avcodec_get_name(audioCodec));
      return false;
    }
    p.m_rate = m_audio->sample_rate;
  }
  // Block the GUI on vblank instead of spinning on a full flip queue.
  // The decoder needs that CPU time on the single-core Xbox.
#ifndef XODK
  m_previousSwapInterval = pbgl_get_swap_interval();
  if (m_previousSwapInterval == 0) pbgl_set_swap_interval(1);
#endif
  return true;
}

#ifndef KODI_XODK_PLAYER_PROBE
void CXboxMP4::GetStreamInfo(VideoStreamInfo& video, AudioStreamInfo& audio) const
{
  const auto describe = [](const AVStream* stream, StreamInfo& info) {
    info.codecName = avcodec_get_name(stream->codecpar->codec_id);
    info.bitrate = static_cast<int>(std::clamp<int64_t>(stream->codecpar->bit_rate, 0, INT_MAX));
    if (const auto* entry = av_dict_get(stream->metadata, "language", nullptr, 0))
      info.language = entry->value;
    if (const auto* entry = av_dict_get(stream->metadata, "title", nullptr, 0))
      info.name = entry->value;
  };
  if (m_videoIndex >= 0)
    describe(m_format->streams[m_videoIndex], video);
  if (m_audioIndex >= 0)
  {
    describe(m_format->streams[m_audioIndex], audio);
    audio.channels = m_audio->ch_layout.nb_channels;
  }
}
#endif

int CXboxMP4::Decode(CXboxPlaybackHost& p, bool video, const AVPacket* packet, double minimumPts)
{
  auto* codec = video ? m_video : m_audio;
  int rc = avcodec_send_packet(codec, packet);
  if (rc < 0) return rc;
  auto* stream = m_format->streams[video ? m_videoIndex : m_audioIndex];
  while ((rc = avcodec_receive_frame(codec, m_frame)) >= 0) {
    // AVI may omit presentation timestamps for reordered MPEG-4 pictures.
    if (video) {
      if (m_frame->best_effort_timestamp == AV_NOPTS_VALUE)
        m_frame->best_effort_timestamp = m_nextVideoTimestamp;
      m_nextVideoTimestamp = m_frame->best_effort_timestamp +
          std::max<int64_t>(1, std::llrint(1.0 / (m_frameRate * av_q2d(stream->time_base))));
    }
    const double pts = m_frame->best_effort_timestamp == AV_NOPTS_VALUE ? minimumPts :
        m_frame->best_effort_timestamp * av_q2d(stream->time_base);
    if (pts >= minimumPts) {
      if (video) {
        if (m_frame->width != p.m_width || m_frame->height != p.m_height ||
            m_frame->format != AV_PIX_FMT_YUV420P) return AVERROR(EINVAL);
        auto* copy = av_frame_clone(m_frame);
        if (!copy) return AVERROR(ENOMEM);
        m_pictures.push_back(copy);
        ++p.m_decodedFrames;
        if (m_pictures.size() > m_pictureLimit) {
          av_frame_free(&m_pictures.front());
          m_pictures.pop_front();
          ++m_overflowPictures;
        }
      } else {
        const int channels = m_frame->ch_layout.nb_channels;
        if (m_frame->format != AV_SAMPLE_FMT_FLTP || channels < 1 || channels > 2 ||
            m_frame->nb_samples > PLM_AUDIO_SAMPLES_PER_FRAME) return AVERROR(EINVAL);
        plm_samples_t samples{};
        samples.count = m_frame->nb_samples;
        const auto* left = reinterpret_cast<const float*>(m_frame->extended_data[0]);
        const auto* right = channels == 2 ? reinterpret_cast<const float*>(m_frame->extended_data[1]) : left;
        for (unsigned i = 0; i < samples.count; ++i)
        {
          samples.interleaved[2*i] = left[i];
          samples.interleaved[2*i+1] = right[i];
        }
        #ifdef KODI_XODK_PLAYER_PROBE
        if (!p.Queue(samples.interleaved, samples.count)) return AVERROR(EIO);
#else
        CNXDKPlayer::AudioFrame(nullptr, &samples, &p);
#endif
      }
    }
    av_frame_unref(m_frame);
  }
  return rc == AVERROR(EAGAIN) || rc == AVERROR_EOF ? 0 : rc;
}

bool CXboxMP4::Present(CXboxPlaybackHost& p, double seconds, double coverage)
{
  const double unit = av_q2d(m_format->streams[m_videoIndex]->time_base);
#ifdef KODI_XODK_PLAYBACK
  if (m_expanded && !p.m_paused)
  {
    std::lock_guard<std::mutex> lock(p.m_frameLock);
    m_media = seconds;
    m_coverage = coverage;
    m_sync = std::chrono::steady_clock::now();
    while (!m_pictures.empty() && m_timed.size() < (coverage > 0.05 ? 9u : 5u))
    {
      m_timed.push_back(m_pictures.front());
      m_pictures.pop_front();
      if (m_timed.size() == 1)
        WakePresentation();
    }
    return true;
  }
  if (m_pictures.empty() || m_pictures.front()->best_effort_timestamp * unit >
                                seconds + (m_expanded && m_stream ? 0.012 : 0))
#else
  if (m_pictures.empty() || m_pictures.front()->best_effort_timestamp * unit > seconds)
#endif
    return true;
#ifdef KODI_XODK_PLAYER_PROBE
  AVFrame* frame = m_pictures.front();
  m_pictures.pop_front();
  bool shown = p.Show(frame);
  av_frame_free(&frame);
  return shown;
#else
#ifndef XODK
  if (UsesYuy2())
#endif
  {
    std::lock_guard<std::mutex> lock(p.m_frameLock);
    // The audio device advances in blocks. Two pictures can become due in a
    // single worker iteration even though the display can still show both.
    const double oldest = seconds - std::max(0.125, 2.0 / m_frameRate);
    if (m_pending && m_pending->best_effort_timestamp * unit >= oldest)
    {
      ++m_busyHandoffs;
      return true;
    }
    if (m_pending)
    {
      ++m_latePictures;
      av_frame_free(&m_pending);
    }
    while (m_pictures.size() > 1 && m_pictures[1]->best_effort_timestamp * unit < oldest)
    {
      av_frame_free(&m_pictures.front());
      m_pictures.pop_front();
      ++m_latePictures;
    }
    m_pending = m_pictures.front();
    m_pictures.pop_front();
    p.m_frameReady = p.m_frameDirty = true;
#ifdef KODI_XODK_PLAYBACK
    WakePresentation();
#endif
    return true;
  }
#ifndef XODK
  AVFrame* latest = nullptr;
  while (!m_pictures.empty() && m_pictures.front()->best_effort_timestamp * unit <= seconds) {
    av_frame_free(&latest);
    latest = m_pictures.front();
    m_pictures.pop_front();
  }
  if (!latest) return true;
  if (!m_scale)
  {
    m_scale = sws_getContext(p.m_width, p.m_height, AV_PIX_FMT_YUV420P,
                             p.m_imageWidth, p.m_imageHeight, AV_PIX_FMT_RGBA, SWS_POINT,
                             nullptr, nullptr, nullptr);
    if (m_scale)
    {
      const auto matrix = latest->colorspace == AVCOL_SPC_BT709 ? SWS_CS_ITU709 : SWS_CS_DEFAULT;
      const auto* coefficients = sws_getCoefficients(matrix);
      sws_setColorspaceDetails(m_scale, coefficients, latest->color_range == AVCOL_RANGE_JPEG,
                               coefficients, 1, 0, 1 << 16, 1 << 16);
    }
  }
  std::lock_guard<std::mutex> lock(p.m_frameLock);
  uint8_t* dst[4] = {p.m_pixels.data()};
  int strides[4] = {p.m_imageWidth * 4};
  bool ok = m_scale && sws_scale(m_scale, latest->data, latest->linesize, 0, p.m_height,
                                  dst, strides) == p.m_imageHeight;
  av_frame_free(&latest);
  if (ok) p.m_frameReady = p.m_frameDirty = true;
  return ok;
#endif
#endif
}

#ifndef KODI_XODK_PLAYER_PROBE
#ifdef XODK
#ifdef KODI_XODK_PLAYBACK
bool CXboxMP4::SelectDue(bool paused)
{
  if (!m_expanded)
    return false;
  if (paused)
  {
    m_sync = std::chrono::steady_clock::now();
    clearDisplayClock();
    return false;
  }
  if (m_pending || m_timed.empty())
    return false;
  const double unit = double(m_videoTimeNum) / m_videoTimeDen;
  const auto elapsed =
      std::chrono::duration<double>(std::chrono::steady_clock::now() - m_sync).count();
  const double now = m_media + std::min(elapsed, m_coverage);
  const auto pts = m_timed.front()->best_effort_timestamp * unit;
  const auto blank = displayBlank();
  if (!displayClock.hz)
    displayClock.begin(now, blank, xodk_video_get_mode().refresh_hz, !!m_audio);
  if (displayClock.hz && m_frameRate > 0 && m_frameRate <= displayClock.hz &&
      m_timed.front()->best_effort_timestamp != AV_NOPTS_VALUE && std::isfinite(pts) &&
      std::isfinite(now))
  {
    // Keep the original audio coverage limit if the decoder or network stalls.
    if (pts > m_media + m_coverage + 0.008)
    {
      prepareAt.store(0);
      nextDue.store(TickMs() + 8);
      return false;
    }
    unsigned target = displayClock.edge(pts);
    int remaining = OmegaCadence::delta(target, blank);
    // A paused or stalled master can move far from the previous epoch. Repair
    // only the display/master relationship, never a delayed picture's PTS.
    if (remaining > 6 && pts - now < 0.05)
    {
      displayClock.begin(now, blank, displayClock.hz, !!m_audio);
      target = displayClock.edge(pts);
      remaining = OmegaCadence::delta(target, blank);
    }
    nextDue.store(0);
    if (remaining > 2)
    {
      prepareAt.store(blank + std::min(remaining - 2, 4));
      return false;
    }
    selectedEdge = target;
    m_pending = m_timed.front();
    m_timed.pop_front();
    displayClock.discipline(now, blank);
    prepareAt.store(0);
    if (!m_timed.empty() && m_timed.front()->best_effort_timestamp != AV_NOPTS_VALUE)
    {
      const auto following = displayClock.edge(m_timed.front()->best_effort_timestamp * unit);
      const int later = OmegaCadence::delta(following, blank);
      if (later > 2)
        prepareAt.store(blank + std::min(later - 2, 4));
    }
    return true;
  }
  selectedEdge = 0;
  prepareAt.store(0);
  const auto wait = m_timed.front()->best_effort_timestamp * unit - now - 0.008;
  if (wait > 0)
  {
    nextDue.store(TickMs() + unsigned(std::min(0.04, wait) * 1000));
    return false;
  }
  m_pending = m_timed.front();
  m_timed.pop_front();
  nextDue.store(m_timed.empty()
                    ? 0
                    : TickMs() + unsigned(std::clamp(m_timed.front()->best_effort_timestamp * unit -
                                                         now - 0.008,
                                                     0., 0.04) *
                                          1000));
  return true;
}

#endif
bool CXboxMP4::DrawPlanar(float x, float y, float width, float height, unsigned alpha)
{
  XboxPlanarPicture picture{};
  if (m_pending)
  {
    std::copy_n(m_pending->data, 3, picture.data);
    std::copy_n(m_pending->linesize, 3, picture.linesize);
    picture.width = m_pending->width;
    picture.height = m_pending->height;
    picture.fullRange = m_pending->color_range == AVCOL_RANGE_JPEG;
    picture.bt709 = m_pending->colorspace == AVCOL_SPC_BT709;
  }
#ifdef KODI_XODK_PLAYBACK
  bool direct = !m_pending && m_displayDirect && m_ring.sets[m_ring.current].held;
  bool ok = false;
  if (m_pending && m_bank)
  {
    if (m_bank->Match(m_pending))
    {
      const int selected =
          m_ring.Pick([](uint32_t f) { return xodk::graphics::gpu::HasPassed(f); });
      if (selected >= 0)
      {
        auto& view = m_ring.sets[selected];
        auto* hold = av_buffer_ref(m_pending->buf[0]);
        if (hold && view.texture.Attach(picture))
        {
          av_buffer_unref(&view.held);
          view.held = hold;
          view.fence = 0;
          m_ring.current = unsigned(selected);
          direct = true;
        }
        else
          av_buffer_unref(&hold);
      }
    }
  }
  if (direct)
  {
    auto& view = m_ring.sets[m_ring.current];
    ok = view.texture.Draw(nullptr, x, y, width, height, alpha);
    // A paused redraw extends only the current set's lifetime.
    view.fence = XboxVideoFence();
    ok = ok && view.fence != 0;
  }
  if (!direct || (!ok && m_pending))
  {
    direct = false;
    ok = m_planar.Draw(m_pending ? &picture : nullptr, x, y, width, height, alpha);
  }
  if (m_pending && ok)
  {
    m_displayDirect = direct;
  }
#else
  const bool ok = m_planar.Draw(m_pending ? &picture : nullptr, x, y, width, height, alpha);
#endif
  if (ok && m_pending && m_stream)
    m_stream->Presented(av_rescale_q(m_pending->best_effort_timestamp,
                                    AVRational{m_videoTimeNum, m_videoTimeDen}, AVRational{1, 1000}));
  if (ok && m_pending && m_firstFrameAfterSeek >= 0)
  {
    const auto pts = av_rescale_q(m_pending->best_effort_timestamp,
                                  AVRational{m_videoTimeNum, m_videoTimeDen}, AVRational{1, 1000});
    CLog::Log(LOGDEBUG, "Xbox movie seek requested {}ms, first drawn picture {}ms", m_firstFrameAfterSeek, pts);
    m_firstFrameAfterSeek = -1;
  }
#ifdef KODI_XODK_PLAYBACK
  if (ok && m_pending)
  {
    swapAt.store(selectedEdge);
    selectedEdge = 0;
    PictureReady().Reset();
    planarIdle.store(m_expanded && m_timed.empty());
  }
#endif
  av_frame_free(&m_pending);
  return ok;
}
#endif
void CXboxMP4::UploadYuy2()
{
  if (!m_pending) return;
  XboxVideo::PackYuy2(m_surface, m_pitch, m_width, m_height, m_pending->data, m_pending->linesize);
  av_frame_free(&m_pending);
}
void CXboxMP4::BindYuy2() const { XboxVideo::BindYuy2(m_surface, m_pitch, m_width, m_height); }

#endif

#ifdef KODI_XODK_PLAYBACK
#include <xodk/runtime/threads.h>

// Limit only the initial refill after an active local seek. Count interleaved
// bytes over the next two seconds. Leave 1 MiB slack in the 4 MiB disk reader
// for moderate windows. A denser window needs a longer head start.
static unsigned DiskSeekReserve(AVFormatContext* format,
                                const AVCodecContext* video,
                                const AVCodecContext* audio,
                                int64_t bytes,
                                int64_t requested,
                                unsigned normal)
{
  constexpr unsigned moderateMs = 135;
  static_assert(moderateMs >= 100 && moderateMs <= 900);

  if (!audio || video->codec_id != AV_CODEC_ID_MPEG4 || video->profile != AV_PROFILE_MPEG4_SIMPLE ||
      video->width != 1280 || video->height != 720 || video->has_b_frames ||
      audio->codec_id != AV_CODEC_ID_AAC || audio->profile != AV_PROFILE_AAC_LOW ||
      audio->sample_rate != 48000 || audio->ch_layout.nb_channels != 2 ||
      format->nb_streams != 2 || format->iformat != av_find_input_format("mov"))
    return normal;

  // Only use an intact index with one entry per 30 Hz picture. Verify the
  // timestamps and byte bounds in the inspected window before trusting it.
  AVStream* v = format->streams[0];
  AVStream* a = format->streams[1];
  const int count = avformat_index_get_entries_count(v);
  const int64_t unit = int64_t{30} * v->time_base.num;
  if (count <= 60 || count != v->nb_frames || v->start_time != 0 ||
      a->nb_frames <= 0 || a->nb_frames != avformat_index_get_entries_count(a) ||
      unit <= 0 || v->time_base.den <= 0 || v->time_base.den % unit ||
      requested <= 0 || requested > int64_t{count} * 1000 / 30 || bytes <= 0)
    return normal;
  const int64_t ticks = v->time_base.den / unit;
  const int64_t first = (requested * 30 + 999) / 1000;
  if (ticks * count != v->duration || first + 60 >= count)
    return normal;
  int64_t start = 0, end = 0;
  for (int i = 0; i <= 60; ++i)
  {
    const auto* entry = avformat_index_get_entry(v, static_cast<int>(first + i));
    if (!entry || (entry->flags & AVINDEX_DISCARD_FRAME) ||
        entry->timestamp != ticks * (first + i) || entry->size <= 0 ||
        entry->pos < end || entry->pos > bytes - entry->size)
      return normal;
    if (i == 0)
      start = entry->pos;
    if (i == 60)
    {
      const int64_t span = entry->pos - start;
      if (span > 3 * 1024 * 1024)
        return normal;
      return std::min(normal, 48u * moderateMs);
    }
    end = entry->pos + entry->size;
  }
  return normal;
}
#endif
bool CXboxMP4::Run(CXboxPlaybackHost& p)
{
#ifdef KODI_XODK_PLAYBACK
  // This disposable thread decodes a single title. Let the render thread
  // wake promptly without changing the mixer or any persistent GUI thread.
  if (m_expanded && !m_stream && p.m_width >= 960)
    xodk_runtime_set_current_thread_priority(XODK_RUNTIME_THREAD_PRIORITY_BELOW_NORMAL);

#endif
  using Clock = std::chrono::steady_clock;
  auto began = Clock::now();
  double start = 0;
  bool eof = false, running = false, paused = false;
  unsigned underruns = 0;
  bool emptyBefore = false;
  std::chrono::steady_clock::duration videoTime{}, audioTime{}, presentTime{};

  unsigned prebuffer = p.m_rate / 8;
  unsigned highWater = p.m_rate / 4;
#if defined(XODK) && !defined(KODI_XODK_PLAYER_PROBE)
  if (m_audio)
  {
    KODI::MEMORY::MemoryStatus memory{};
    KODI::MEMORY::GetMemoryStatus(&memory);
    // Reserve half the currently available memory for Kodi, the codec and GPU.
    // Budget for aligned YUV420 planes with an extra row of macroblocks.
    const unsigned stride = (p.m_width + 127) & ~63u;
    const unsigned height = (p.m_height + 63) & ~31u;
    const unsigned frameBytes = stride * height * 3 / 2;
    if (KODI::MEMORY::TitleMemoryBudget(memory) < 96 * 1024 * 1024 && memory.availPhys < 8 * 1024 * 1024)
    {
      // Keep space for the renderer, reference frames and audio while the
      // library window is handing off the screen to the player.
      const auto limit = std::clamp<uint64_t>(memory.availPhys / 2 / frameBytes, 3, m_pictureLimit);
      m_pictureLimit = static_cast<unsigned>(limit);
      const auto audioLimit = static_cast<unsigned>(p.m_rate * (m_pictureLimit - 1) / m_frameRate);
      highWater = std::min(highWater, audioLimit);
      prebuffer = std::min(prebuffer, highWater);
    }
    else if (p.m_width >= 960 && KODI::MEMORY::TitleMemoryBudget(memory) >= 96 * 1024 * 1024)
    {
      const auto limit = std::min<uint64_t>(32, memory.availPhys / 2 / frameBytes);
      if (limit > m_pictureLimit)
      {
        m_pictureLimit = static_cast<unsigned>(limit);
        // The audio device rejects queues over one second. Leave room for a packet.
        const double seconds = std::min(0.9, (m_pictureLimit - 4) / m_frameRate);
        highWater = std::max(highWater, static_cast<unsigned>(p.m_rate * seconds));
        prebuffer = highWater * 9 / 10;
      }
    }
    CLog::Log(LOGDEBUG, "MP4 buffer: {} pictures, {} startup samples, {} high water",
              m_pictureLimit, prebuffer, highWater);
  }
#endif
  auto lastProgress = began;
  auto lastAudioSubmit = began;
  unsigned previousQueue = 0;
  unsigned diagnostics = 0;
  double lastMedia = -1;
  // The audio device supplies the master clock while it has samples. A video
  // stream can legally continue for seconds after the final audio packet.
  const AVStream* audioStream = m_audio ? m_format->streams[m_audioIndex] : nullptr;
  const double audioEnd = audioStream && audioStream->duration > 0
      ? ((audioStream->start_time == AV_NOPTS_VALUE ? 0 : audioStream->start_time) +
         audioStream->duration) * av_q2d(audioStream->time_base)
      : -1;
  bool videoTail = false;
  double tailPosition = 0;
  auto tailStart = began;
#ifdef KODI_XODK_PLAYBACK
  OmegaCadence::HandoffWatch timedHandoff;
#endif
#ifndef KODI_XODK_PLAYER_PROBE
  auto finalHandoff = Clock::time_point{};
#endif
  if (p.m_start > 0) p.m_seek = static_cast<int64_t>(p.m_start * 1000);
  bool seekPictureNeeded = false;
  unsigned seekReserve = prebuffer;
  const auto readPacket = [&]() {
    int rc =
#ifdef KODI_XODK_APPLICATION
        m_stream ? m_stream->Read(m_packet) :
#endif
        av_read_frame(m_format, m_packet);
    if (rc == AVERROR_EOF) {
      rc = Decode(p, true, nullptr, start);
      if (!rc && m_audio) rc = Decode(p, false, nullptr, start);
      eof = true;
    } else if (rc >= 0) {
      const auto beforeDecode = Clock::now();
      if (m_packet->stream_index == m_videoIndex) {
        rc = Decode(p, true, m_packet, start);
        videoTime += Clock::now() - beforeDecode;
      } else if (m_packet->stream_index == m_audioIndex) {
        const auto beforeSamples = p.m_audioSamples;
        rc = Decode(p, false, m_packet, start);
        if (p.m_audioSamples != beforeSamples) lastAudioSubmit = Clock::now();
        audioTime += Clock::now() - beforeDecode;
      }
      av_packet_unref(m_packet);
    }
    if (rc < 0) { CLog::Log(LOGERROR, "MP4 decoder error {}", rc); return false; }
    return true;
  };
  auto report = began;
  while (!p.m_bStop && !p.m_failed) {
#ifdef KODI_XODK_PLAYER_PROBE
    p.Poll();
#endif
    const auto requested = p.m_seek.exchange(-1);
    if (requested >= 0) {
#ifdef KODI_XODK_APPLICATION
      if (m_stream)
      {
        if (!m_stream->Seek(requested))
          return false;
      }
      else
#endif
      if (av_seek_frame(m_format, -1, requested * 1000, AVSEEK_FLAG_BACKWARD) < 0) return false;
      ClearPictures();
      seekPictureNeeded = true;
      seekReserve = prebuffer;
#ifdef KODI_XODK_PLAYBACK
      if (running && !paused && !p.m_paused && m_disk && !m_stream &&
          m_videoIndex == 0 && m_audioIndex == 1 && m_frameRate == 30 && p.m_rate == 48000)
        seekReserve = DiskSeekReserve(m_format, m_video, m_audio, m_disk->Size(), requested, prebuffer);
#endif
      {
        std::lock_guard<std::mutex> lock(p.m_frameLock);
#ifdef KODI_XODK_PLAYBACK
        for (auto* f : m_timed) av_frame_free(&f);
        m_timed.clear();
#endif
        av_frame_free(&m_pending);
        p.m_frameDirty = false;
#if defined(XODK) && !defined(KODI_XODK_PLAYER_PROBE)
#ifdef KODI_XODK_PLAYBACK
        clearDisplayClock();
        WakePresentation();
#endif
        m_firstFrameAfterSeek = requested;
#endif
      }
      avcodec_flush_buffers(m_video);
      if (m_audio) {
        avcodec_flush_buffers(m_audio);
        XboxPauseAudio(p.m_audioDevice, 1);
        XboxClearAudio(p.m_audioDevice);
      }
      p.m_audioSamples = 0;
      start = requested / 1000.0;
      m_nextVideoTimestamp = std::llrint(start / av_q2d(m_format->streams[m_videoIndex]->time_base));
      lastMedia = -1;
      videoTail = false;
#ifdef KODI_XODK_PLAYBACK
      timedHandoff.reset();
#endif
#ifndef KODI_XODK_PLAYER_PROBE
      finalHandoff = {};
#endif
      eof = running = false;
      emptyBefore = false;
      previousQueue = 0;
      lastAudioSubmit = Clock::now();
      began = Clock::now();
#ifdef KODI_XODK_PLAYER_PROBE
      p.SetPosition(requested);
#else
      auto& cache = CDataCacheCore::GetInstance();
      const auto offset = requested - cache.GetPlayTime();
      cache.SetPlayTimes(0, requested, 0, p.m_duration * 1000);
      cache.SeekFinished(offset);
      p.m_callback.OnPlayBackSeek(requested, offset);
#endif
    }
    if (p.m_paused) {
#ifdef KODI_XODK_PLAYBACK
      timedHandoff.reset();
#endif
      if (!paused && m_audio) XboxPauseAudio(p.m_audioDevice, 1);
      paused = true;
      seekReserve = prebuffer;
      // A seek while paused still needs one new picture. Keep the audio
      // device paused and retain decoded samples for a seamless restart.
      if (seekPictureNeeded && m_pictures.empty() && !eof)
      {
        if (!readPacket()) return false;
        continue;
      }
      if (seekPictureNeeded && !m_pictures.empty())
      {
        const double pts = m_pictures.front()->best_effort_timestamp *
                           av_q2d(m_format->streams[m_videoIndex]->time_base);
        if (!Present(p, pts)) return false;
      }
      seekPictureNeeded = false;
      const auto before = Clock::now();
      SDL_Delay(5);
      const auto delay = Clock::now() - before;
      began += delay;
      tailStart += delay;
#ifndef KODI_XODK_PLAYER_PROBE
      if (finalHandoff != Clock::time_point{})
        finalHandoff += delay;
#endif
      lastProgress = Clock::now();
      continue;
    }
    if (paused && m_audio && running) XboxPauseAudio(p.m_audioDevice, 0);
    paused = false;
    const unsigned queued = m_audio ? XboxQueuedBytes(p.m_audioDevice)/8 : 0;
    // Never delay the normal startup gate or release audio alone on the shorter path.
    if (!running && (!m_audio || queued >= prebuffer || eof ||
                     (queued >= seekReserve && m_pictures.size() >= 4))) {
#ifdef KODI_XODK_PLAYBACK
      {
        std::lock_guard<std::mutex> lock(p.m_frameLock);
        clearDisplayClock();
        displayClock.begin(start, displayBlank(), xodk_video_get_mode().refresh_hz, !!m_audio);
      }
#endif
      if (m_audio) XboxPauseAudio(p.m_audioDevice, 0);
      running = true;
      began = Clock::now();
    }
    const double submittedEnd = m_audio ? start + p.m_audioSamples / static_cast<double>(p.m_rate) : start;
    const bool allAudioSubmitted = audioEnd >= 0 && submittedEnd + 0.001 >= audioEnd;
    const bool empty = running && m_audio && queued == 0 && !eof && !allAudioSubmitted;
    if (empty && !emptyBefore)
    {
      ++underruns;
      if (diagnostics++ < 8)
        CLog::Log(LOGDEBUG, "Movie audio queue empty at {}ms: last queue {} samples, "
                  "{}ms since audio submission, {} of {} pictures buffered",
                  static_cast<int64_t>(submittedEnd * 1000), previousQueue,
                  std::chrono::duration_cast<std::chrono::milliseconds>(
                      Clock::now() - lastAudioSubmit).count(), m_pictures.size(), m_pictureLimit);
    }
    previousQueue = queued;
    emptyBefore = empty;
    double now = start;
    if (running) {
      now += m_audio ? (p.m_audioSamples - queued) / static_cast<double>(p.m_rate)
                     : std::chrono::duration<double>(Clock::now()-began).count();
      if (m_audio && !queued && !videoTail &&
          (allAudioSubmitted || eof || m_pictures.size() >= m_pictureLimit))
      {
        tailPosition = now;
        tailStart = Clock::now();
        videoTail = true;
      }
      if (queued)
        videoTail = false;
      if (videoTail)
        now = tailPosition + std::chrono::duration<double>(Clock::now() - tailStart).count();
      // A sparse interleave can deliver another audio packet after the
      // bounded video queue filled. Let the device catch up without rewinding.
      now = std::max(lastMedia, now);
      if (now != lastMedia) lastProgress = Clock::now();
      else if (Clock::now() - lastProgress > std::chrono::seconds(4)) {
        CLog::Log(LOGERROR, "MP4 playback clock stalled at {}ms with {} queued samples",
                  int64_t(now*1000), queued);
        return false;
      }
      lastMedia = now;
      const auto beforePresent = Clock::now();
      const auto queuedPictures = m_pictures.size();
#ifdef KODI_XODK_PLAYBACK
      // Cover a blocked movie read only while previously submitted audio can
      // keep running. Never extrapolate past the last queued sample.
      const double coverage = !m_stream && m_audio && m_pictureLimit >= 12 && p.m_rate > 0
                                  ? std::min(0.25, queued / double(p.m_rate))
                                  : 0.05;
      if (!Present(p, now, coverage))
        return false;
#else
      if (!Present(p, now)) return false;
#endif
      if (m_pictures.size() < queuedPictures)
        seekPictureNeeded = false;
      presentTime += Clock::now() - beforePresent;
#ifdef KODI_XODK_PLAYER_PROBE
      p.SetPosition(static_cast<int64_t>(now*1000));
#else
      CDataCacheCore::GetInstance().SetPlayTimes(0, now*1000, 0, p.m_duration*1000);
#endif
    }
    const bool fullTail = running && (allAudioSubmitted || videoTail) &&
                          m_pictures.size() >= m_pictureLimit;
    const bool silentWait = running && !m_audio && !m_pictures.empty();
    bool finished = eof && !queued && m_pictures.empty();
#ifndef KODI_XODK_PLAYER_PROBE
#ifdef KODI_XODK_PLAYBACK
    if (m_expanded)
    {
      // Present cannot empty m_pictures while the timed queue is full.
      // Watch all waits that require a draw, including before demux EOF.
      if ((eof && !queued) || fullTail || silentWait)
      {
        std::lock_guard<std::mutex> lock(p.m_frameLock);
        const auto* front = m_timed.empty() ? nullptr : m_timed.front();
        finished = finished && !m_pending && !front;
        const bool due = m_pending || (front && (front->best_effort_timestamp == AV_NOPTS_VALUE ||
            front->best_effort_timestamp * (double(m_videoTimeNum) / m_videoTimeDen) <= m_media));
        if (timedHandoff.expired(Clock::now(), p.m_presentedFrames.load(), due) &&
            !p.m_bStop && !p.m_paused && p.m_seek.load() < 0)
        {
          CLog::Log(LOGERROR, "MP4 renderer did not consume a due picture");
          return false;
        }
      }
      else
        timedHandoff.reset();
    }
    else
#endif
    if (finished)
    {
      std::lock_guard<std::mutex> lock(p.m_frameLock);
      finished = !m_pending;
      if (!finished)
      {
        if (finalHandoff == Clock::time_point{})
          finalHandoff = Clock::now();
        else if (Clock::now() - finalHandoff > std::chrono::seconds(4))
        {
          CLog::Log(LOGERROR, "MP4 renderer did not consume the final picture");
          return false;
        }
      }
    }
#endif
    if (Clock::now()-report >= std::chrono::seconds(5) || finished) {
      CLog::Log(LOGINFO, "MP4 wall={}ms media={}ms decoded={} presented={} samples={} underruns={}",
                std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-began).count(),
                int64_t(now*1000), p.m_decodedFrames, p.m_presentedFrames.load(), p.m_audioSamples, underruns);
      CLog::Log(LOGDEBUG, "MP4 cumulative worker time: video {}ms audio {}ms presentation {}ms",
                std::chrono::duration_cast<std::chrono::milliseconds>(videoTime).count(),
                std::chrono::duration_cast<std::chrono::milliseconds>(audioTime).count(),
                std::chrono::duration_cast<std::chrono::milliseconds>(presentTime).count());
      CLog::Log(LOGDEBUG, "MP4 pending handoffs deferred={} late pictures={} buffer drops={} queued={}",
                m_busyHandoffs, m_latePictures, m_overflowPictures, m_pictures.size());
      report = Clock::now();
    }
    if (finished) break;
    if (fullTail || eof || silentWait || (m_audio && queued > highWater))
    {
      SDL_Delay(1);
      continue;
    }
    if (!readPacket()) return false;
  }
  return !p.m_failed;
}
