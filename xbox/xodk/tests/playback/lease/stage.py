# SPDX-License-Identifier: GPL-2.0-or-later
"""Isolated, optional expiry of inactive fenced texture readers on the GUI thread."""
import argparse
import hashlib
from pathlib import Path

PLANAR = '5b40bd619f839b3b427399bd04d590616c3bb68bd9bed75b4b22083adccd4baa'
CORE = 'b2fb7413e70515477cfc96579cd1938180805201bfc9979756d24f25a887247b'
AUDIT = '24e473916a9682cb938ecfb1a6ad76083cc9d828ce96cbd91d5a72c24a82f89c'


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def once(s, old, new):
    if s.count(old) != 1:
        raise ValueError(f"expected one occurrence of {old}")
    return s.replace(old, new)


def section(text):
    left = text.index("  bool direct=!m_pending")
    right = text.index("  if (ok && m_pending && m_stream)", left)
    return text[left:right]


def patch(stage, retire, counts):
    cores = stage / "xbmc/cores"
    mp4 = cores / "XboxMP4.cpp"
    planar = cores / "XboxPlanarVideo.h"
    header = planar.read_text()
    text = mp4.read_text()
    core = section(text)
    if sha(header) != PLANAR or sha(core) != CORE:
        raise ValueError("need the pristine staged three-set planar renderer")
    if counts and sha((stage / "Audit.h").read_text().rstrip("\n")+"\n") != AUDIT:
        raise ValueError("unrecognized trace layout")
    if not (retire or counts):
        raise ValueError("no change requested")
    add = ""
    if retire:
        header = once(header, "#include <cstdint>", "#include <cstdint>\n#include <cstddef>")
        header = once(header, 'extern "C" uint32_t XboxVideoFence();', '''extern "C" uint32_t XboxVideoFence();
extern "C" bool XboxRetireVideoPlanes(const GLuint*, const uint8_t*, std::size_t, uint32_t);''')
        header = once(header, '  void Release()', '''  bool Retire(const uint8_t* data, std::size_t size, uint32_t fence)
  {
    return Allocated() && XboxRetireVideoPlanes(m_planes, data, size, fence);
  }

  void Release()''')
        add = '''
    // The active set may be redrawn indefinitely, even after its last
    // semaphore passed. Do not retire it on copy fallback, pause or seek.
    for (unsigned i=0; i<XboxVideoRing::Size; ++i)
    {
      if (i == m_ring.current) continue;
      auto& old = m_ring.sets[i];
      if (!old.held || !old.fence ||
          !old.texture.Retire(old.held->data, old.held->size, old.fence))
        continue;
      // Only a confirmed, fully detached set can give its reference back.
      av_buffer_unref(&old.held);
      old.fence = 0;
    }'''
    updated = core
    if counts:
        updated = once(updated, '  bool ok=false;', '''  bool ok=false;
  unsigned reason=0;''')
        updated = once(updated, '    if (m_bank->Match(m_pending))', '''    reason = 1;
    if (m_bank->Match(m_pending))''')
        updated = once(updated, '      if (selected>=0)', '''      reason = selected < 0 ? 2 : 0;
      if (selected>=0)''')
        add = "\n    unsigned retired = 0;" + add.replace("      old.fence = 0;", "      old.fence = 0;\n      ++retired;")
        tag = 0xA2 if retire else 0xA1
        add += '''
    // Lab-only reserved header words. Count only successful new draws.
    if (!direct && reason)
      ma::data[ma::DETOUR] += reason == 1 ? 1u : 0x10000u;
    const auto slots = m_bank ? m_bank->count.load(std::memory_order_relaxed) : 0u;
    ma::data[ma::MICROS] = (@TAG@u << 24) | (slots << 16) |
                           ((ma::data[ma::MICROS] + retired) & 0xffffu);'''.replace('@TAG@',hex(tag))
    updated = once(updated, '    m_displayDirect=direct;\n', '    m_displayDirect=direct;' + add + '\n')
    text = once(text, core, updated)
    if retire:
        planar.write_text(header, newline="\n")
    mp4.write_text(text,newline="\n")
    print("staged", "retire" if retire else "control", "counts" if counts else "clean", sha(text))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage",type=Path)
    p.add_argument("--control",action="store_true")
    p.add_argument("--counts",action="store_true")
    a=p.parse_args()
    base = a.stage.resolve(strict=True)
    if not (base/".playback-scratch").is_file() or (base/".git").exists() or base.name.lower()=="port":
        raise SystemExit("Use a disposable stage containing .playback-scratch")
    for name in ("XboxMP4.cpp", "XboxPlanarVideo.h"):
        path = base / "xbmc/cores" / name
        if path.resolve(strict=True) != path or path.stat().st_nlink > 1:
            raise SystemExit("Only independent regular files may be staged")
    patch(base,not a.control,a.counts)
