# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
import shutil,sys
import argparse
parser=argparse.ArgumentParser(description="Generate single-player playback instrumentation in a fresh scratch stage")
parser.add_argument('stage',type=Path)
parser.add_argument('--ring', action='store_true')
parser.add_argument('--audio', action='store_true', help='Also link both audio observer objects')
args=parser.parse_args()
src=args.stage.resolve()
if not (src/'.playback-scratch').is_file() or (src/'Audit.h').exists():
 raise SystemExit("Use an untouched stage marked with an empty .playback-scratch file")
name=('Ring' if args.ring else 'Copy')+('MixApu' if args.audio else '')
base=Path(__file__).parent
inc=(base/'Audit.h').read_text()
if 'Mix' in name:inc='#define OMEGA_MIXER\n'+inc
if 'Apu' in name:inc='#define OMEGA_AUDIO_OBSERVER\n'+inc
(src/'Audit.h').write_text(inc)
def load(rel):
 global s,p
 p=src/rel
 s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
def save():
 p.write_text(s)
def addinclude(anchor):
 edit(anchor,'''#include "Audit.h"
namespace ma = MovieAudit;
'''+anchor)
load('xbmc/windowing/xbox/WinSystemXboxGL.cpp')
addinclude('void CWinSystemXboxGL::PresentRenderImpl(bool rendered)')
edit('    SDL_GL_SwapWindow(m_window);','''  {
    const unsigned before=ma::waiting ? omega_next_frame() : 0;
    const bool success=SDL_GL_SwapWindow(m_window);
    ma::swapped(before,success);
  }''')
save()
load('xbmc/cores/NXDKPlayer.cpp')
addinclude('CNXDKPlayer::CNXDKPlayer(IPlayerCallback& callback)')
edit('  CloseFile(true);\n#ifdef XODK','  CloseFile(true);\n  ma::begin();\n#ifdef XODK')
edit('  if (wasPlaying && !reopen) m_callback.OnPlayBackStopped();','  ma::finish();\n  if (wasPlaying && !reopen) m_callback.OnPlayBackStopped();')
save()
load('xbmc/cores/XboxMP4.cpp')
addinclude('bool CXboxMP4::DrawPlanar(float x, float y, float width, float height, unsigned alpha)')
edit('  XboxPlanarPicture picture{};', '''  const auto drawStart=std::chrono::steady_clock::now();
  XboxPlanarPicture picture{};''')
edit('    PictureReady().Reset();\n    planarIdle.store(m_timed.empty());','''    const auto drawn=std::chrono::steady_clock::now();
    const auto elapsed=std::chrono::duration<double>(drawn-m_sync).count();
    const auto ptsUs=av_rescale_q(m_pending->best_effort_timestamp,
                             m_format->streams[m_videoIndex]->time_base, AVRational{1,1000000});
    const auto syncUs=static_cast<unsigned>(std::max(0.,m_media+std::min(m_coverage,elapsed))*1000000.);
    ma::draw(static_cast<unsigned>(ptsUs),syncUs,
             std::chrono::duration_cast<std::chrono::microseconds>(drawn-drawStart).count(),'''+('direct' if 'Ring' in name else 'false')+''');
    PictureReady().Reset();
    planarIdle.store(m_timed.empty());''')
edit('    m_firstFrameAfterSeek = -1;', '''    ma::data[ma::SEEKPTS]=pts;
    ma::data[ma::SEEKDRAW]=ma::now();
    m_firstFrameAfterSeek = -1;''')
edit('  auto lastProgress = began;', '''  auto& a = ma::data;
  a[ma::W]=p.m_width; a[ma::H]=p.m_height;
  a[ma::FPS1000]=unsigned(m_frameRate*1000+.5); a[ma::HZ]=p.m_rate;
  a[ma::PRE]=prebuffer; a[ma::HIGH]=highWater; a[ma::LIMIT]=m_pictureLimit;
  a[ma::RUNMS]=ma::now(); a[ma::SOURCE]=!!m_stream;
  auto lastProgress = began;''')
edit('  const auto readPacket = [&]() {','''  auto sampleTime=ma::now();
  const auto readPacket = [&]() {
    auto beforeRead=ma::now();''')
edit('    if (rc == AVERROR_EOF) {','''    const auto delta=ma::now()-beforeRead;
    a[ma::READMS]+=delta;
    ++a[ma::READCOUNT];
    a[ma::MAXREAD]=std::max(a[ma::MAXREAD],delta);
    if (rc == AVERROR_EOF) {''')
edit('        videoTime += Clock::now() - beforeDecode;', '''        const auto duration=Clock::now()-beforeDecode;
        a[ma::MAXDECODE]=std::max(a[ma::MAXDECODE],unsigned(std::chrono::duration_cast<std::chrono::microseconds>(duration).count()));
        videoTime += duration;''')
edit('    if (requested >= 0) {','''    if (requested >= 0) {
      a[ma::SEEK]=requested;
      a[ma::SEEKMS]=ma::now();''')
edit('      running = true;\n      began = Clock::now();','''      running = true;
      if (!a[ma::PLAYMS])
      {
        auto cpu=ma::GetProcessorTimes();
        a[ma::PLAYMS]=cpu.elapsedMilliseconds;
        a[ma::IDLE0]=cpu.idleMilliseconds;
        a[ma::FRAME0]=ma::GetVerticalBlankCount();
      }
      began = Clock::now();''')
edit('    previousQueue = queued;', '''    if (ma::now()-sampleTime>=250)
    {
      a[ma::KIBMIN]=std::min(a[ma::KIBMIN],ma::KiB());
      sampleTime=ma::now();
    }
    a[ma::MAXQUEUED]=std::max(a[ma::MAXQUEUED],queued);
    previousQueue = queued;''')
edit('    if (finished) break;', '    if (finished) {a[ma::FINISHED]=1;break;}')
edit('  return !p.m_failed;\n}', '''  const auto last=ma::GetProcessorTimes();
  a[ma::ENDMS]=last.elapsedMilliseconds;
  a[ma::IDLE1]=last.idleMilliseconds;
  a[ma::FRAME1]=ma::GetVerticalBlankCount();
  a[ma::KIBMIN]=std::min(a[ma::KIBMIN],ma::KiB());
  a[ma::DECODED]=p.m_decodedFrames; a[ma::RENDERED]=p.m_presentedFrames.load();
  a[ma::SAMPLES]=p.m_audioSamples; a[ma::QUEUE_DRY]=underruns;
  a[ma::LATE]=m_latePictures; a[ma::OVERRUN]=m_overflowPictures;
  a[ma::AUDIOMS]=std::chrono::duration_cast<std::chrono::milliseconds>(audioTime).count();
  a[ma::VIDEOMS]=std::chrono::duration_cast<std::chrono::milliseconds>(videoTime).count();
  return !p.m_failed;
}''')
if 'Mix' in name:
 edit('if (!running && (!m_audio || queued >= prebuffer || eof)) {','''if (!running && (!m_audio || queued >= prebuffer || eof)) {
      if (m_audio) omega_audio_watch(p.m_audioDevice);''')
 edit('    const bool empty = running && m_audio', '''    if (running && m_audio && (eof || allAudioSubmitted) && !a[ma::POST])
    {
      // Stop counting when the last known sample has been enqueued. Intentional
      // end padding is neither an audio underrun nor evidence of continuity.
      omega_audio_watch(nullptr);
      a[ma::POST]=ma::now();
    }
    const bool empty = running && m_audio''')
 edit('      a[ma::SEEK]=requested;', '''      omega_audio_watch(nullptr);
      a[ma::POST]=0;
      a[ma::SEEK]=requested;''')
 save()
 load('xbmc/cores/NXDKPlayer.cpp')
 edit('    SDL_DestroyAudioStream(m_audioDevice);','    omega_audio_watch(nullptr);\n    SDL_DestroyAudioStream(m_audioDevice);')
save()
