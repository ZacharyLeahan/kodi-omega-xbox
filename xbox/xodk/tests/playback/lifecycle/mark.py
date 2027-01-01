# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
import sys,shutil
# Work on an explicit scratch copy. Keep the YouTube translation unit here
# beside the directory, and supply its original parent as an include path.
import argparse
ap=argparse.ArgumentParser(description="Add diagnostic shutdown markers to a disposable playback stage")
ap.add_argument('stage',type=Path)
ap.add_argument('--ring',action='store_true')
args=ap.parse_args()
src=args.stage.resolve()
if not (src/'.playback-scratch').is_file() or (src/'Life.h').exists():
 raise SystemExit("Use a fresh stage marked with an empty .playback-scratch file")
if not (src/'YouTubeStream.cpp').is_file():
 raise SystemExit("Copy xodk/application/addons/YouTubeStream.cpp into the scratch root first")
name='Ring' if args.ring else 'Copy'

shutil.copyfile(Path(__file__).with_name('Life.h'),src/'Life.h')
def load(file):
 global p,s
 p=src/file
 s=p.read_text()
 if not s.startswith('#include "Life.h"'):s='#include "Life.h"\n'+s
def edit(old,new):
 global s
 assert s.count(old)==1,(old,s.count(old))
 s=s.replace(old,new)
def bracket(old,tag):
 edit(old,'\n    life("'+tag+'+",this);\n    '+old+'\n    life("'+tag+'-",this);')
def start(old,tag):
 edit(old,old+'\n  life("'+tag+'+",this);\n  LifeExit finish{"'+tag+'-",this};')
def save():
 p.write_text(s)
load('xbmc/cores/NXDKPlayer.cpp')
start('bool CNXDKPlayer::OpenFile(const CFileItem& file, const CPlayerOptions& options)\n{','open')
start('void CNXDKPlayer::Process()\n{','worker')
start('bool CNXDKPlayer::CloseFile(bool reopen)\n{','close')
edit('const bool wasPlaying = m_playing.exchange(false);','const bool wasPlaying = m_playing.exchange(false);\n  life("stop",this,wasPlaying,reopen);')
for old,tag in [('StopThread();','join'),('CloseSubtitles(m_playedItem.get());','subtitles'),('SDL_DestroyAudioStream(m_audioDevice);','destroy.audio'),('SDL_QuitSubSystem(SDL_INIT_AUDIO);','quit.audio'),('FlushRenderer();','renderer'),('m_mp4.reset();','movie.reset'),('m_mpeg2.reset();','mpeg.reset'),('m_music.reset();','music.reset'),('m_file.Close();','file.close'),('Create();','create'),('m_callback.OnPlayBackStarted(file);','callback.start'),('if (wasPlaying && !reopen) m_callback.OnPlayBackStopped();','callback.stop')]:
 if old=='m_mpeg2.reset();':old='\n  m_mpeg2.reset();'
 if old=='m_file.Close();' and s.count(old)!=1:old='\n  m_file.Close();\n  m_width = m_height = m_rate = 0;'
 bracket(old,tag)
edit('m_callback.OnPlayerCloseFile(*item, bookmark);','{ life("bookmark+",this); m_callback.OnPlayerCloseFile(*item, bookmark); life("bookmark-",this); }')
edit('const bool ok = m_mp4->Run(*this);','const bool ok = m_mp4->Run(*this);\n    life("run.return",this,ok,m_bStop);')
edit('if (m_mp4 && m_mp4->HasPlanarTextures())\n  {','if (m_mp4 && m_mp4->HasPlanarTextures())\n  {\n    life("gfx.lock+",this);')
edit('m_mp4->ReleasePlanarTextures();','''life("gfx.lock-",this);
    life("gpu.fence+",this);
    glFinish();
    life("gpu.fence-",this);
    life("gpu.release+",this);
    m_mp4->ReleasePlanarTextures();
    life("gpu.release-",this);''')
s=s.replace('if (ok) m_callback.OnPlayBackEnded();','if (ok) { life("callback.eof+",this); m_callback.OnPlayBackEnded(); life("callback.eof-",this); }')
save()
load('xbmc/cores/XboxMP4.cpp')
start('CXboxMP4::~CXboxMP4()\n{','movie.destroy')
edit('  ClearPictures();\n  for(auto* f : m_timed)','  life("frames",this,m_pictures.size(),m_timed.size());\n  ClearPictures();\n  for(auto* f : m_timed)')
for old,tag in [('avcodec_free_context(&m_video);','video.free'),('avcodec_free_context(&m_audio);','audio.free'),('avformat_close_input(&m_format);','format.close'),('avio_context_free(&m_io);','avio.free')]:
 bracket(old,tag)
edit('life("avio.free-",this);','life("avio.free-",this);\n  if (m_stream) {life("network.release+",this); m_stream.reset(); life("network.release-",this);}')
edit('const auto requested = p.m_seek.exchange(-1);','const auto requested = p.m_seek.exchange(-1);\n    if (requested>=0) life("seek+",this,requested);')
edit('p.m_callback.OnPlayBackSeek(requested, offset);','p.m_callback.OnPlayBackSeek(requested, offset);\n      life("seek-",this,requested,offset);')
edit('m_firstFrameAfterSeek = -1;', 'life("seek.draw",this,m_firstFrameAfterSeek,pts);\n    m_firstFrameAfterSeek = -1;')
if 'Ring' in name:
 edit('  bool direct=!m_pending','''  const bool first = m_pending && !m_planar.Allocated() && !m_ring.Allocated();
  if (first) life("gpu.upload+",this,m_pending->width,m_pending->height);
  bool direct=!m_pending''')
 edit('  if (ok && m_pending && m_stream)','  if (first) life("gpu.upload-",this,ok,direct);\n  if (ok && m_pending && m_stream)')
 edit('  const auto end=m_ring.Allocated()', '''  int readers=0;
  for (auto& set : m_ring.sets) if (set.held) ++readers;
  life("ring.retire+",this,readers);
  const auto end=m_ring.Allocated()''')
 edit('  const bool drained=end && xodk::graphics::gpu::WaitForFence(end,2000);','''  const bool drained=end && xodk::graphics::gpu::WaitForFence(end,2000);
  life("ring.retire-",this,end,drained);''')
 edit('      view.fence=end;\n  }','''      view.fence=end;
  }
  for (auto& set : m_ring.sets) life("ring.retained",this,!!set.held,set.fence);''')
else:
 edit('const bool ok = m_planar.Draw(','''const bool first = m_pending && !m_planar.Allocated();
  if (first) life("gpu.upload+",this,m_pending->width,m_pending->height);
  const bool ok = m_planar.Draw(''')
 edit('if (ok && m_pending && m_stream)','if (first) life("gpu.upload-",this,ok);\n  if (ok && m_pending && m_stream)')
save()
load('xbmc/filesystem/XboxHttpFile.cpp')
bracket('Receive(fd, remaining);','lan.worker')
bracket('worker.join();','lan.join')
bracket('m_ahead.reset();','lan.release')
save()
load('YouTubeStream.cpp')
edit('return Download(n);','life("yt.fetch+",this,video,n); LifeExit done{"yt.fetch-",this}; return Download(n);')
start('  ~Lane()\n  {','yt.lane')
save()

load('xbmc/filesystem/FileFactory.cpp')
edit('if (url.IsProtocol("http")) return new CXboxHttpFile();','if (url.IsProtocol("http")) { auto* f=new CXboxHttpFile(); life("http.factory",f,sizeof(*f)); return f; }')
save()
load('xbmc/filesystem/XboxHttpFile.cpp')
start('CXboxHttpFile::~CXboxHttpFile()\n{','http.destroy')
s=s.replace('  CXboxHttpFile probe;','  life("http.probe",this);\n  CXboxHttpFile probe;')
save()
