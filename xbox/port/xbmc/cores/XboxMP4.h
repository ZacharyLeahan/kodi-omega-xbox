// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <cstdint>
#include <deque>
#include <chrono>
#ifdef KODI_XODK_APPLICATION
#include <memory>
namespace KODI::Xbox::YouTube { class Stream; }
#endif
#include <string>
struct AVCodecContext;
struct AVFormatContext;
struct AVIOContext;
struct AVPacket;
struct AVFrame;
#ifdef KODI_XODK_PLAYBACK
struct XboxSurfaceBank;
struct AVBufferRef;
#endif
struct SwsContext;
#if defined(XODK) && !defined(KODI_XODK_APPLICATION)
#define KODI_XODK_PLAYER_PROBE
class CXodkPlayer;
using CXboxPlaybackHost = CXodkPlayer;
#else
class CNXDKPlayer;
using CXboxPlaybackHost = CNXDKPlayer;
#endif

#if defined(XODK) && !defined(KODI_XODK_PLAYER_PROBE)
#include "XboxPlanarVideo.h"
#ifdef KODI_XODK_PLAYBACK
// All sets belong to the render thread. Each holds one independent GPU reader.
struct XboxVideoRing
{
  struct Set
  {
    CXboxPlanarVideo texture;
    AVBufferRef* held{};
    uint32_t fence{};
  };
  static constexpr unsigned Size = 3;
  Set sets[Size]{};
  unsigned current = Size - 1;
  bool Allocated() const
  {
    for (const auto& view : sets)
      if (view.held || view.texture.Allocated())
        return true;
    return false;
  }
  template<class Ready>
  int Pick(Ready ready) const
  {
    for (unsigned distance = 1; distance <= Size; ++distance)
    {
      const unsigned i = (current + distance) % Size;
      const auto& view = sets[i];
      if (!view.held || (view.fence && ready(view.fence)))
        return int(i);
    }
    return -1;
  }
};

#endif
#endif
#ifdef KODI_XODK_PLAYBACK
#include "DiskAhead.h"
namespace XFILE
{
class CFile;
}
#endif
class CXboxMP4
{
#ifdef KODI_XODK_PLAYBACK
  std::unique_ptr<DiskAhead<XFILE::CFile>> m_disk;
  bool m_expanded{};
#endif
public:
#ifndef KODI_XODK_PLAYER_PROBE
  void GetStreamInfo(struct VideoStreamInfo& video, struct AudioStreamInfo& audio) const;
#endif
  ~CXboxMP4();
  bool Open(const std::string& path, CXboxPlaybackHost& player, double& fps, bool videoOnly);
  float PixelAspectRatio() const { return m_pixelAspect; }
#if defined(XODK) && !defined(KODI_XODK_PLAYER_PROBE)
#ifdef KODI_XODK_PLAYBACK
  // GUI thread only. False for a new picture or an inactive planar renderer.
  static void WaitForMpeg(double seconds);
  static bool WaitWhileIdle();
  bool HasPlanarTextures() const { return m_planar.Allocated() || m_ring.Allocated(); }
  void ReleasePlanarTextures();
  bool SelectDue(bool paused);
#else
  bool HasPlanarTextures() const { return m_planar.Allocated(); }
  void ReleasePlanarTextures() { m_planar.Release(); }
#endif
  bool DrawPlanar(float x, float y, float width, float height, unsigned alpha);
#endif
  bool UsesYuy2() const { return m_surface != nullptr; }
  void UploadYuy2();
  void BindYuy2() const;
  bool Run(CXboxPlaybackHost& player);
private:
#if defined(XODK) && !defined(KODI_XODK_PLAYER_PROBE)
  CXboxPlanarVideo m_planar;
#ifdef KODI_XODK_PLAYBACK
  XboxVideoRing m_ring;
  XboxSurfaceBank* m_bank{};
  bool m_displayDirect{};

  std::deque<AVFrame*> m_timed;
  double m_media{}, m_coverage{0.05};
  std::chrono::steady_clock::time_point m_sync{};
#endif
  // Immutable after Open. The renderer must never walk the worker's demux context.
  int m_videoTimeNum{}, m_videoTimeDen{1};
  std::shared_ptr<KODI::Xbox::YouTube::Stream> m_stream;
  int64_t m_firstFrameAfterSeek{-1};
#endif
  int Decode(CXboxPlaybackHost& player, bool video, const AVPacket* packet, double minimumPts);
  bool Present(CXboxPlaybackHost& player, double seconds, double coverage = 0.05);
  void ClearPictures();
  AVFormatContext* m_format{};
  AVIOContext* m_io{};
  AVCodecContext* m_video{};
  AVCodecContext* m_audio{};
  AVPacket* m_packet{};
  AVFrame* m_frame{};
  SwsContext* m_scale{};
  unsigned char* m_surface{};
  int m_previousSwapInterval{-1};
  unsigned m_pitch{}, m_width{}, m_height{};
  AVFrame* m_pending{};
  unsigned m_busyHandoffs{}, m_latePictures{}, m_overflowPictures{};
  unsigned m_pictureLimit{12};
  double m_frameRate{};
  float m_pixelAspect{1.0f};
  int64_t m_nextVideoTimestamp{};
  int m_videoIndex{-1}, m_audioIndex{-1};
  std::deque<AVFrame*> m_pictures;
};
