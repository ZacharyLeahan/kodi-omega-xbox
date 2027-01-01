// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
// Opt-in single-player lab instrumentation, XODK only. No disk I/O during the movie.
#include <xodk/console/system.hpp>
#include <xodk/runtime/memory.hpp>
#include <xodk/graphics/gpu.hpp>
#include <cstdio>
#include <chrono>
#include <algorithm>
#include <cstdint>

extern "C" unsigned omega_next_frame();
extern "C" unsigned omega_frame_vblank(unsigned);
#ifdef OMEGA_AUDIO_OBSERVER
extern "C" unsigned omega_underruns();
extern "C" unsigned omega_audio_drops();
extern "C" unsigned omega_audio_frames();
extern "C" unsigned omega_audio_opens();
extern "C" unsigned omega_audio_hz();
extern "C" unsigned omega_audio_chunk_frames();
extern "C" unsigned omega_audio_lead_tick_ms();
extern "C" int omega_audio_buffered_ms();
#else
inline unsigned omega_underruns() {return 0;}
inline unsigned omega_audio_drops() {return 0;}
#endif

#ifdef OMEGA_MIXER
extern "C" void omega_audio_watch(const void*);
extern "C" unsigned omega_audio_requested_frames();
extern "C" unsigned omega_audio_short_reads();
extern "C" unsigned omega_audio_missing_frames();
extern "C" unsigned omega_audio_read_errors();
extern "C" unsigned omega_audio_stream_rate();
#endif

namespace MovieAudit
{
using xodk::console::system::GetProcessorTimes;
using xodk::graphics::gpu::GetVerticalBlankCount;
inline unsigned KiB() { return xodk::runtime::memory::GetAvailableMemoryBytes()/1024; }
using Word=uint32_t;
// Header values are a fixed-size array of LE32 words. Counters with different
// writers occupy distinct words. Consume after worker join and GL release only.
enum Header {
  MAGIC, WATCH, W, H, FPS1000, HZ, OPENMS, RUNMS, PLAYMS, ENDMS, CLOSEMS, IDLE0,
  IDLE1, KIB0, KIBMIN, KIB1, DECODED, RENDERED, QUEUE_DRY, OVERRUN, LATE, SAMPLES,
  FINISHED, DRAWS, LOST, SEEK, SEEKMS, SEEKPTS, SEEKDRAW, SWAPFAIL, AUDIO0, AUDIO1,
  DROP0, DROP1, LIMIT, PRE, HIGH, MAXREAD, READMS, READCOUNT, MAXDECODE, VIDEOMS,
  AUDIOMS, SOURCE, APUFRAME0, ABI, APUFRAME1, APUHZ, PENDING, MAXQUEUED, CHUNK,
  FRAME0, FRAME1, OPEN0, OPEN1, DIRECT, DETOUR, REQUEST, SHORTREAD, MISSING, READERR, MIXRATE, MICROS, POST, HEADER=64
};
struct Event {
  Word ptsUs, drawMs, idle, audioUs, blankAtDraw, serial, shown, drawUs, audioLead;
};
static_assert(sizeof(Event)==36);
inline Event events[24000];
inline Word data[HEADER];
inline unsigned waiting;
inline bool active;
inline unsigned now() {return GetProcessorTimes().elapsedMilliseconds;}
inline void begin()
{
  std::fill_n(data,HEADER,0u);
  data[MAGIC]=0x464d4f31;
  data[ABI]=sizeof(Event);
  data[OPENMS]=now();
  data[KIB0]=data[KIBMIN]=KiB();
  data[AUDIO0]=omega_underruns();
  data[DROP0]=omega_audio_drops();
#ifdef OMEGA_AUDIO_OBSERVER
  data[WATCH]=1;
  data[APUFRAME0]=omega_audio_frames();
  data[OPEN0]=omega_audio_opens();
#endif
#ifdef OMEGA_MIXER
  data[REQUEST]=omega_audio_requested_frames();
  data[SHORTREAD]=omega_audio_short_reads();
  data[MISSING]=omega_audio_missing_frames();
  data[READERR]=omega_audio_read_errors();
#endif
  waiting=0;
  active=true;
}
inline void draw(Word ptsUs, Word audioUs, Word us, bool direct)
{
  if (!active) return;
  if (waiting) {++data[LOST];waiting=0;}
  if (data[DRAWS]>=std::size(events)) {++data[LOST];return;}
  auto t=GetProcessorTimes();
  if (direct) ++data[DIRECT];
  unsigned lead=0xffffffffu;
#ifdef OMEGA_AUDIO_OBSERVER
  const unsigned lag=t.elapsedMilliseconds-omega_audio_lead_tick_ms();
  const int ring=omega_audio_buffered_ms();
  if (ring>=0 && lag<65535) lead=(lag<<16)|unsigned(ring);
#endif
  events[data[DRAWS]]={ptsUs,t.elapsedMilliseconds,t.idleMilliseconds,audioUs,
                       GetVerticalBlankCount(),0,0,us,lead};
  waiting=++data[DRAWS];
}
inline void swapped(unsigned before,bool ok)
{
  if (!waiting) return;
  if (ok && before && omega_next_frame()==before+1)
    events[waiting-1].serial=before;
  else
    ++data[SWAPFAIL];
  waiting=0;
}
inline void finish()
{
  if (!active) return;
  active=false;
  data[CLOSEMS]=now();
  data[KIB1]=KiB();
  data[AUDIO1]=omega_underruns();
  data[DROP1]=omega_audio_drops();
  data[PENDING]=waiting;
#ifdef OMEGA_MIXER
  omega_audio_watch(nullptr);
  data[REQUEST]=omega_audio_requested_frames()-data[REQUEST];
  data[SHORTREAD]=omega_audio_short_reads()-data[SHORTREAD];
  data[MISSING]=omega_audio_missing_frames()-data[MISSING];
  data[READERR]=omega_audio_read_errors()-data[READERR];
  data[MIXRATE]=omega_audio_stream_rate();
#endif
#ifdef OMEGA_AUDIO_OBSERVER
  data[APUFRAME1]=omega_audio_frames();
  data[OPEN1]=omega_audio_opens();
  data[APUHZ]=omega_audio_hz();
  data[CHUNK]=omega_audio_chunk_frames();
#endif
  if (!data[W]) return;
  if (data[DRAWS])
  {
    unsigned last=events[data[DRAWS]-1].serial;
    // The final queued buffer can still be awaiting the following vblank.
    for (int i=0;i<4 && last && !omega_frame_vblank(last);++i)
      SDL_Delay(17);
    for (unsigned i=0; i<data[DRAWS]; ++i)
      events[i].shown=events[i].serial ? omega_frame_vblank(events[i].serial) : 0;
  }
  if (auto* f=std::fopen("Q:\\screen.bin","wb"))
  {
    std::fwrite(data,sizeof(*data),HEADER,f);
    std::fwrite(events,sizeof(*events),data[DRAWS],f);
    std::fclose(f);
  }
}
}
