# SPDX-License-Identifier: GPL-2.0-or-later
"""Apply to a fresh staged Omega source after optional measurement instrumentation, never a checkout."""
from pathlib import Path
import argparse
work=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('stage',type=Path)
parser.add_argument('--copy-control',action='store_true',
                    help='Keep decoder geometry and allocations but use the regular upload renderer')
args=parser.parse_args()
d=args.stage.resolve()/'xbmc/cores'
if any((p/'.git').exists() for p in (d,d.parent,d.parent.parent)):
    raise SystemExit('A disposable staging directory is required.')
# The tracked xbox/port overlay is a nested directory, not a Git root.
import subprocess
protected = ['XboxMP4.cpp', 'XboxMP4.h', 'XboxPlanarVideo.h']
if d.parent.parent.name.lower() == 'port' and d.parent.parent.parent.name.lower() == 'xbox':
    raise SystemExit('Refusing the Omega source overlay.')
if d.resolve() != d or any((d / file).is_symlink() for file in protected):
    raise SystemExit('Use regular files in a disposable stage.')
if any((a / '.git').exists() for a in d.parents):
    tracked = subprocess.run(['git', '-C', d, 'ls-files', '--', *protected],
                             stdout=subprocess.PIPE, check=True).stdout
    if tracked:
        raise SystemExit('Refusing to edit tracked source files.')
files={}
def patch(name, old, new):
    p=d/name
    s=files.get(p) or p.read_text()
    if s.count(old)!=1: raise RuntimeError((name,old,s.count(old)))
    files[p]=s.replace(old,new)
def cpp(a,b): patch('XboxMP4.cpp',a,b)
def hdr(a,b): patch('XboxMP4.h',a,b)
def gl(a,b): patch('XboxPlanarVideo.h',a,b)
hdr('struct AVFrame;', '''struct AVFrame;
struct XboxSurfaceBank;
struct AVBufferRef;
#include <atomic>''')
hdr('#include "XboxPlanarVideo.h"', '#include "XboxPlanarVideo.h"\n'+(work/'ring.inc').read_text())
hdr('  CXboxPlanarVideo m_planar;', '''  CXboxPlanarVideo m_planar;
  XboxVideoRing m_ring;
  XboxSurfaceBank* m_bank{};
  bool m_displayDirect{};
  std::atomic<unsigned> m_bound{0}, m_copied{0}, m_gpuBusy{0};''')
hdr('return m_planar.Allocated();', 'return m_planar.Allocated() || m_ring.Allocated();')
hdr('void ReleasePlanarTextures() { m_planar.Release(); }','void ReleasePlanarTextures();')
gl('struct XboxPlanarPicture', '''extern "C" bool XboxBindVideoPlanes(const GLuint*,const uint8_t* const*,const int*,int,int);
extern "C" uint32_t XboxVideoFence();
struct XboxPlanarPicture''')
gl('  void Release()', '''  // Borrowed objects are always separate from textures owned by the copy path.
  bool Attach(const XboxPlanarPicture& p)
  {
    if (!Allocated())
    {
      glActiveTexture(GL_TEXTURE0);
      GLint prior=0;
      glGetIntegerv(GL_TEXTURE_BINDING_2D,&prior);
      glGenTextures(3,m_planes);
      for (auto plane : m_planes)
      {
        if (!plane) continue;
        glBindTexture(GL_TEXTURE_2D,plane);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
      }
      glBindTexture(GL_TEXTURE_2D,static_cast<GLuint>(prior));
      if (glGetError()!=GL_NO_ERROR || !m_planes[0] || !m_planes[1] || !m_planes[2])
      {
        glDeleteTextures(3,m_planes);
        for(auto& plane : m_planes) plane=0;
        return false;
      }
    }
    if (!XboxBindVideoPlanes(m_planes,p.data,p.linesize,p.width,p.height))
      return false;
    m_full=p.fullRange;
    m_hd=p.bt709;
    return true;
  }

  void Release()''')
cpp('void CXboxMP4::ClearPictures()', '''#if defined(XODK) && !defined(KODI_XODK_PLAYER_PROBE)
''' + (work/'surface.inc').read_text() + '''
void CXboxMP4::ReleasePlanarTextures()
{
  // Fence every pending use before deleting borrowed texture objects, then
  // wait once for the newest fence, not once per set. Keep unconfirmed refs.
  const auto end=m_ring.Allocated() ? XboxVideoFence() : 0u;
  for (auto& view : m_ring.sets)
    view.texture.Release();
  m_planar.Release();
  m_displayDirect=false;
  const bool drained=end && xodk::graphics::gpu::WaitForFence(end,2000);
  for (auto& view : m_ring.sets)
  {
    if (view.held && (drained ||
        (view.fence && xodk::graphics::gpu::HasPassed(view.fence))))
    {
      av_buffer_unref(&view.held);
      view.fence=0;
    }
    else if (view.held && end)
      view.fence=end;
  }
}
#endif

void CXboxMP4::ClearPictures()''')
cpp('  avcodec_free_context(&m_video);','''  avcodec_free_context(&m_video);
#if defined(XODK) && !defined(KODI_XODK_PLAYER_PROBE)
  for (auto& view : m_ring.sets)
  {
    if (!view.held) continue;
    if (!view.texture.Allocated() && view.fence && xodk::graphics::gpu::HasPassed(view.fence))
      av_buffer_unref(&view.held);
    else
      CLog::Log(LOGERROR,"MP4 GPU fence unconfirmed, quarantining a decoder surface");
  }
  delete m_bank;
#endif''')
cpp('  p.m_width = m_video->width;', '''#if defined(XODK) && !defined(KODI_XODK_PLAYER_PROBE)
  if ((videoCodec==AV_CODEC_ID_H264 || videoCodec==AV_CODEC_ID_MPEG4) &&
      m_video->width>0 && m_video->width<=1280 && m_video->height>0 && m_video->height<=720 &&
      (m_video->codec->capabilities & AV_CODEC_CAP_DR1) && !m_video->active_thread_type &&
      !m_video->opaque && m_video->get_buffer2==avcodec_default_get_buffer2)
  {
    m_bank=new (std::nothrow) XboxSurfaceBank;
    if (m_bank)
    {
      m_video->opaque=m_bank;
      m_video->get_buffer2=XboxGetSurface;
    }
  }
#endif
  p.m_width = m_video->width;''')
cpp('  const bool ok = m_planar.Draw(m_pending ? &picture : nullptr, x, y, width, height, alpha);', '''  bool direct=!m_pending && m_displayDirect && m_ring.sets[m_ring.current].held;
  bool ok=false;
  if (m_pending && m_bank)
  {
    if (m_bank->Match(m_pending))
    {
      const int selected=m_ring.Pick([](uint32_t f){return xodk::graphics::gpu::HasPassed(f);});
      if (selected<0)
        m_gpuBusy.fetch_add(1,std::memory_order_relaxed);
      else
      {
        auto& view=m_ring.sets[selected];
        auto* hold=av_buffer_ref(m_pending->buf[0]);
        if (hold && view.texture.Attach(picture))
        {
          av_buffer_unref(&view.held);
          view.held=hold;
          view.fence=0;
          m_ring.current=unsigned(selected);
          direct=true;
        }
        else av_buffer_unref(&hold);
      }
    }
  }
  if (direct)
  {
    auto& view=m_ring.sets[m_ring.current];
    ok=view.texture.Draw(nullptr,x,y,width,height,alpha);
    // A paused redraw extends only the current set's lifetime.
    view.fence=XboxVideoFence();
    ok=ok && view.fence!=0;
  }
  if (!direct || (!ok && m_pending))
  {
    direct=false;
    ok=m_planar.Draw(m_pending ? &picture : nullptr,x,y,width,height,alpha);
  }
  if (m_pending && ok)
  {
    m_displayDirect=direct;
    (direct ? m_bound : m_copied).fetch_add(1,std::memory_order_relaxed);
  }''')
if 'events=%u startms=%u' in files[d/'XboxMP4.cpp']:
    cpp('events=%u startms=%u','events=%u startms=%u direct=%u copied=%u busy=%u slots=%u')
    cpp('filmCount,filmZero);','filmCount,filmZero,m_bound.load(),m_copied.load(),m_gpuBusy.load(),m_bank ? m_bank->count.load() : 0u);')
else:
    hdr('  std::atomic<unsigned> m_bound{0}, m_copied{0}, m_gpuBusy{0};','')
    cpp('      if (selected<0)\n        m_gpuBusy.fetch_add(1,std::memory_order_relaxed);\n      else','      if (selected>=0)')
    cpp('    (direct ? m_bound : m_copied).fetch_add(1,std::memory_order_relaxed);','')
if args.copy_control:
    cpp('  if (m_pending && m_bank)', '  if (false && m_pending && m_bank) // A/B control')
for p,s in files.items(): p.write_text(s)
