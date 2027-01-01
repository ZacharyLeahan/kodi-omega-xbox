// SPDX-License-Identifier: GPL-2.0-or-later
// Run through test_handoff.py. It supplies the two live player methods.
// Use one sample per millisecond, 25 fps video, and an optional first audio packet.
// The single-threaded scheduler controls exactly when the renderer makes progress.
#include "XboxCadence.h"

#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <mutex>
#include <string>
#include <vector>

#define XODK
#define KODI_XODK_APPLICATION
#define KODI_XODK_PLAYBACK
static int ms, deadline, count, nPackets, packetTime, audioDuration, firstPTS, pauseAt, resumeAt,
    seekAt, stopAt, consumeFrom, step, nextDraw, afterSeek, codecDelay;
static unsigned queuedBytes;
static bool pausedDevice, abortTest, sent;
static std::string error;

// The ordinary scenarios below retain the clock-driven scheduler. For the
// refill checks drive requests directly at the device release boundary.
enum class Refill
{
  None, Active, Resume, Interrupt, Paused, NoDisk, Stream, Reversed, OtherFps,
  OtherRate, NormalReserve, NoPictures, Replace
};
static struct
{
  Refill mode{};
  int reads{}, requests{}, releases{}, attempts{};
} refill;
static void OnRelease();

struct SimClock : std::chrono::steady_clock
{
  static auto now() { return time_point{} + std::chrono::milliseconds(100 + ms); }
};

enum
{
  LOGERROR,
  LOGDEBUG,
  LOGINFO,
  XODK_RUNTIME_THREAD_PRIORITY_BELOW_NORMAL,
  AVSEEK_FLAG_BACKWARD,
  AVERROR_EOF = -7000
};
constexpr int64_t AV_NOPTS_VALUE = INT64_MIN;
struct CLog
{
  template<class... T>
  static void Log(int level, const char* fmt, const T&...)
  {
    if (level == LOGERROR)
      error = fmt;
  }
};
struct AVStream
{
  int64_t duration, start_time;
  double time_base;
};
struct AVFormatContext
{
  AVStream* streams[2];
};
struct AVPacket
{
  int stream_index;
};
struct AVFrame
{
  int64_t best_effort_timestamp;
};
static std::vector<AVFrame> source;
static int av_read_frame(AVFormatContext*, AVPacket* packet)
{
  if (refill.mode != Refill::None)
  {
    packet->stream_index = refill.reads++ % 2;
    if (refill.mode == Refill::NoPictures && refill.requests)
      packet->stream_index = 1;
    return 0;
  }
  if (!sent && packetTime)
  {
    sent = true;
    packet->stream_index = 1;
    return 0;
  }
  packet->stream_index = 0;
  if (nPackets == 7 && codecDelay)
  {
    ms += codecDelay;
    queuedBytes = 0;
  }
  return nPackets == count ? AVERROR_EOF : 0;
}
static int av_seek_frame(AVFormatContext*, int, int64_t, int)
{
  if (refill.mode != Refill::None)
  {
    ++refill.requests;
    refill.reads = 0;
  }
  nPackets = afterSeek;
  sent = false;
  return 0;
}
static void av_packet_unref(AVPacket*)
{
}
static void av_frame_free(AVFrame** frame)
{
  *frame = nullptr;
}
static void avcodec_flush_buffers(int)
{
}
static double av_q2d(double v)
{
  return v;
}
static void XboxPauseAudio(int, int enable)
{
  pausedDevice = !!enable;
  if (!enable && refill.mode != Refill::None)
    OnRelease();
}
static unsigned XboxQueuedBytes(int)
{
  return queuedBytes;
}
static void XboxClearAudio(int)
{
  queuedBytes = 0;
}
static void xodk_runtime_set_current_thread_priority(int)
{
}
static void clearDisplayClock()
{
}
static void WakePresentation()
{
}
static int displayBlank()
{
  return 0;
}
static OmegaCadence::Timeline displayClock;
struct VideoMode
{
  int refresh_hz;
};
static VideoMode xodk_video_get_mode()
{
  return {60};
}
struct CDataCacheCore
{
  static CDataCacheCore& GetInstance()
  {
    static CDataCacheCore cache;
    return cache;
  }
  int64_t GetPlayTime() { return 0; }
  void SetPlayTimes(int, double, int, double) {}
  void SeekFinished(int64_t) {}
};
namespace KODI::MEMORY
{
struct MemoryStatus
{
  uint64_t availPhys{50 * 1024 * 1024};
};
void GetMemoryStatus(MemoryStatus*)
{
}
unsigned TitleMemoryBudget(MemoryStatus&)
{
  return 128 * 1024 * 1024;
}
} // namespace KODI::MEMORY
struct Callback
{
  void OnPlayBackSeek(int64_t, int64_t) {}
};
struct CXboxPlaybackHost
{
  std::atomic<bool> m_bStop{}, m_failed{}, m_paused{};
  std::atomic<int64_t> m_seek{-1};
  std::atomic<unsigned> m_presentedFrames{};
  unsigned m_audioDevice{}, m_audioSamples{}, m_rate{1000}, m_decodedFrames{};
  int m_width{640}, m_height{360};
  bool m_frameDirty{}, m_frameReady{};
  double m_start{}, m_duration{900};
  std::mutex m_frameLock;
  Callback m_callback;
};
struct Stream
{
  int Read(AVPacket* packet)
  {
    return refill.mode == Refill::Stream ? av_read_frame(nullptr, packet) : AVERROR_EOF;
  }
  bool Seek(int64_t) { return true; }
};
struct Disk
{
  int64_t Size() const { return 0; }
};
static unsigned DiskSeekReserve(AVFormatContext*, int, int, int64_t, int64_t, unsigned normal)
{
  // This tests the caller. test_seek_reserve.py separately compiles the
  // real index helper with valid and damaged index entries.
  assert(normal == 6000);
  ++refill.attempts;
  return refill.mode == Refill::NormalReserve ? normal : 3600;
}
struct CXboxMP4
{
  Disk* m_disk{};
  bool m_expanded{true};
  AVStream v{0, 0, .001}, a{audioDuration, 0, .001};
  AVFormatContext av{{&v, &a}};
  AVFormatContext* m_format{&av};
  AVPacket pkt{};
  AVPacket* m_packet{&pkt};
  Stream* m_stream{};
  std::deque<AVFrame*> m_timed, m_pictures;
  AVFrame* m_pending{};
  int m_videoIndex{}, m_audioIndex{1}, m_audio{packetTime > 0}, m_video{1};
  double m_frameRate{25}, m_media{}, m_coverage{};
  int m_videoTimeNum{1}, m_videoTimeDen{1000};
  SimClock::time_point m_sync;
  int64_t m_nextVideoTimestamp{}, m_firstFrameAfterSeek{};
  unsigned m_pictureLimit{12}, m_busyHandoffs{}, m_latePictures{}, m_overflowPictures{};
  bool Present(CXboxPlaybackHost&, double, double = 0.05);
  bool Run(CXboxPlaybackHost&);
  void ClearPictures() { m_pictures.clear(); }
  int Decode(CXboxPlaybackHost& p, bool video, AVPacket* packet, double)
  {
    if (!packet)
      return 0;
    if (!video)
    {
      p.m_audioSamples += packetTime;
      queuedBytes += packetTime * 8;
      if (refill.requests == 1 && refill.reads == 2)
      {
        if (refill.mode == Refill::Interrupt)
          p.m_paused = true;
        if (refill.mode == Refill::Replace)
          p.m_seek = 220;
      }
      return 0;
    }
    m_pictures.push_back(&source[nPackets++]);
    if (m_pictures.size() > m_pictureLimit)
    {
      ++m_overflowPictures;
      m_pictures.pop_front();
    }
    ++p.m_decodedFrames;
    return 0;
  }
};
static CXboxMP4* movie;
static CXboxPlaybackHost* player;
static std::vector<int> displayed;
static void SDL_Delay(int duration)
{
  // This is the worker's real polling boundary. Simulate device drain, UI
  // requests and zero or one GUI handoff before the next worker iteration.
  auto& p = *player;
  auto& m = *movie;
  ms += duration;
  if (!pausedDevice)
    queuedBytes -= std::min(queuedBytes, unsigned(duration * 8));
  if (ms >= deadline)
  {
    abortTest = true;
    p.m_bStop = true;
  }
  if (ms >= stopAt)
    p.m_bStop = true;
  if (ms >= seekAt)
  {
    p.m_seek = afterSeek * 40;
    seekAt = INT32_MAX;
  }
  p.m_paused = ms >= pauseAt && ms < resumeAt;
  const bool drain = !p.m_paused && ms >= nextDraw && ms >= consumeFrom;
  if (drain && !m.m_timed.empty() &&
      (m.m_timed.front()->best_effort_timestamp == AV_NOPTS_VALUE ||
       m.m_timed.front()->best_effort_timestamp <= m.m_media * 1000.0 + .01))
  {
    displayed.push_back(int(m.m_timed.front() - source.data()));
    ++p.m_presentedFrames;
    m.m_timed.pop_front();
    nextDraw = ms + step;
  }
  else if (m.m_pending && ms >= consumeFrom)
  {
    displayed.push_back(int(m.m_pending - source.data()));
    ++p.m_presentedFrames;
    m.m_pending = nullptr;
  }
}

// Inject the production Present and Run methods here.

enum Result
{
  TIMEOUT,
  BLOCKED,
  FINISHED,
  STOPPED
};
static Result run(const char* name,
                  int frames,
                  int audio,
                  int span,
                  int drawAt = INT32_MAX,
                  int spacing = 1,
                  int first = 0,
                  int pause = 0,
                  int resume = 0,
                  int seek = INT32_MAX,
                  int stop = INT32_MAX,
                  int slow = 0)
{
  deadline = 60000;
  count = frames;
  packetTime = audio;
  audioDuration = span;
  step = spacing;
  consumeFrom = drawAt;
  pauseAt = pause;
  resumeAt = resume;
  seekAt = seek;
  stopAt = stop;
  firstPTS = first;
  codecDelay = slow;
  ms = nPackets = nextDraw = queuedBytes = 0;
  afterSeek = 3;
  pausedDevice = true;
  abortTest = sent = false;
  displayed.clear();
  error.clear();
  source.clear();
  for (int i = 0; i < count; ++i)
    source.push_back({firstPTS + 40 * i});
  CXboxMP4 m;
  CXboxPlaybackHost p;
  movie = &m;
  player = &p;
  bool ok = m.Run(p);
  Result r = abortTest ? BLOCKED : !ok ? TIMEOUT : p.m_bStop ? STOPPED : FINISHED;
  std::printf("%-22s t=%5d  read=%3d  held=%zu+%zu  shown=%3u  %s%s\n", name, ms, nPackets,
              m.m_timed.size(), m.m_pictures.size(), p.m_presentedFrames.load(),
              abortTest ? "HUNG "
              : ok      ? p.m_bStop ? "STOP" : "DRAINED"
                        : "WATCHDOG ",
              error.c_str());
  std::fflush(stdout);
  assert(!p.m_failed);
  if (!ok)
    assert(error.find("MP4 renderer") == 0);
  if (r == FINISHED)
  {
    assert(m.m_timed.empty() && !m.m_pending && m.m_pictures.empty());
    assert(!m.m_overflowPictures && !m.m_latePictures);
    const unsigned start = seek == INT32_MAX ? 0u : afterSeek;
    assert(displayed.size() == unsigned(frames) - start);
    for (unsigned i = 0; i < displayed.size(); ++i)
      assert(displayed[i] == int(i + start));
  }
  return r;
}
static void OnRelease()
{
  assert(!player->m_paused);
  ++refill.releases;
  if (refill.releases == 1 && refill.mode != Refill::Resume)
  {
    assert(queuedBytes / 8 == 6000);
    player->m_seek = 120;
    player->m_paused = refill.mode == Refill::Paused;
    return;
  }
  const bool early = refill.mode == Refill::Active;
  assert(queuedBytes / 8 == (early ? 3600u : 6000u));
  if (early)
    assert(nPackets - afterSeek == 4);
  player->m_bStop = true;
}

static void TestRefill(Refill mode)
{
  // 1,200 samples per packet and a 6,000-sample normal threshold. The
  // shorter reserve is ready after three pairs, but needs a fourth picture.
  refill = {mode};
  ms = nPackets = queuedBytes = pauseAt = resumeAt = nextDraw = 0;
  deadline = seekAt = stopAt = consumeFrom = INT32_MAX;
  sent = abortTest = false;
  pausedDevice = true;
  audioDuration = -1;
  count = 100;
  packetTime = 1200;
  afterSeek = 3;
  source.clear();
  for (int i = 0; i < count; ++i)
    source.push_back({40 * i});
  Stream stream;
  Disk disk;
  CXboxMP4 m;
  CXboxPlaybackHost p;
  player = &p;
  movie = &m;
  m.m_disk = mode == Refill::NoDisk ? nullptr : &disk;
  m.m_frameRate = mode == Refill::OtherFps ? 24 : 30;
  p.m_rate = mode == Refill::OtherRate ? 47999 : 48000;
  if (mode == Refill::Resume)
    p.m_start = .12;
  if (mode == Refill::Stream)
    m.m_stream = &stream;
  if (mode == Refill::Reversed)
    std::swap(m.m_videoIndex, m.m_audioIndex);

  assert(m.Run(p) && !p.m_failed && !abortTest);
  const bool eligible = mode == Refill::Active || mode == Refill::Interrupt ||
                        mode == Refill::Replace || mode == Refill::NormalReserve ||
                        mode == Refill::NoPictures;
  assert(refill.attempts == (eligible ? 1 : 0));
  assert(refill.releases == (mode == Refill::Resume ? 1 : 2));
  assert(refill.requests == (mode == Refill::Stream ? 0 : mode == Refill::Replace ? 2 : 1));
  assert(!m.m_overflowPictures && !m.m_latePictures);
  refill = {};
}

int main()
{
  // The watchdog must reject these stalls even with a moving media clock.
  // The test harness would otherwise break out after 60 simulated seconds.
  const Result stalled = TIMEOUT;
  assert(run("silent pre-EOF", 6, 0, 0) == stalled);
  assert(ms == 4001);
  assert(run("audio EOF pending", 10, 200, -1) == stalled);
  assert(ms == 4201);
  assert(run("audio declared tail", 40, 200, 200) == stalled);
  assert(ms == 4001);
  assert(run("audio unknown tail", 40, 200, -1, INT32_MAX, 1, 0, 0, 0, INT32_MAX, INT32_MAX, 200) ==
         stalled);
  assert(ms == 4201);
  assert(run("last single frame", 1, 0, 0) == TIMEOUT);
  assert(ms == 4001);
  assert(run("stop in wait", 10, 0, 0, INT32_MAX, 1, 0, 0, 0, INT32_MAX, 3999) == STOPPED);
  assert(ms == 3999);
  // The same waits must permit slow progress and successful recovery.
  assert(run("sparse resumes", 8, 0, 0, 0, 1, 40000) == FINISHED);
  assert(run("silent normal", 100, 0, 0, 0) == FINISHED);
  assert(run("audio normal", 19, 200, 200, 0) == FINISHED);
  assert(run("late recovery", 10, 0, 0, 3999) == FINISHED);
  assert(run("paused", 10, 0, 0, 16000, 1, 0, 3000, 15000) == FINISHED);
  assert(run("seek", 10, 0, 0, 6500, 1, 0, 0, 0, 3000) == FINISHED);
  assert(run("paused seek", 10, 0, 0, 5000, 1, 0, 2000, 12000, 3000) == FINISHED);
  assert(run("slow progress", 5, 0, 0, 3000, 3000) == FINISHED);
  assert(run("sparse held", 8, 0, 0, INT32_MAX, 1, 40000) == stalled);
  assert(ms == 44001);
  std::puts("PASS 15 handoff scenarios including expected watchdog errors");
  for (auto mode : {Refill::Active, Refill::Resume, Refill::Interrupt, Refill::Paused,
                    Refill::NoDisk, Refill::Stream, Refill::Reversed, Refill::OtherFps,
                    Refill::OtherRate, Refill::NormalReserve, Refill::NoPictures, Refill::Replace})
    TestRefill(mode);
  std::puts("PASS 12 seek refill scenarios");
}
