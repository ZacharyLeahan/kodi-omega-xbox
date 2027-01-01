#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Apply an optional display clock to a disposable, already staged Omega trial."""
from pathlib import Path
import sys

root = Path(sys.argv[1]).resolve()
if not root.name.startswith("stage") or (root / ".git").exists():
    raise SystemExit("Expected a disposable stage... directory")
mp = root / "xbmc/cores/XboxMP4.cpp"
win = root / "xbmc/windowing/xbox/WinSystemXboxGL.cpp"
m = mp.read_text()
w = win.read_text()


def edit(old, new):
    global m
    if m.count(old) != 1:
        raise SystemExit("Expected one playback anchor " + repr(old[:60]))
    m = m.replace(old, new, 1)


clock = Path(__file__).with_name("Cadence.h").read_text().replace("#pragma once", "")
support = r'''
#include <xodk/graphics/gpu.hpp>
#include <xodk/graphics/video.h>
#include <thread>

namespace
{
// The single fullscreen player owns the timeline. Its worker sets an epoch
// while holding the frame lock. The GUI thread consumes it under the same lock.
// Neither the idle hint nor the swap gate requires that lock.
OmegaCadence::Timeline displayClock;
std::atomic<unsigned> prepareAt{0}, swapAt{0};
unsigned selectedEdge{};
unsigned displayBlank() { return xodk::graphics::gpu::GetVerticalBlankCount(); }
void clearDisplayClock()
{
  displayClock = {};
  selectedEdge = 0;
  prepareAt.store(0);
  swapAt.store(0);
}
}

// This runs in PresentRenderImpl, after the picture lock has been released.
// The draw can start two edges early. Let the GPU submit at the edge before
// the target. Never wait on the GPU's unbounded VBlank event or spin.
extern "C" void OmegaBeforeVideoSwap(bool rendered)
{
  const auto target = swapAt.exchange(0);
  if (!rendered || !target) return;
  const unsigned prior = target - 1;
  if (OmegaCadence::delta(prior, displayBlank()) != 1) return;
  using namespace std::chrono;
  const auto until = steady_clock::now() + milliseconds(22);
  do
  {
    std::this_thread::sleep_for(milliseconds(1));
  } while (OmegaCadence::delta(prior, displayBlank()) == 1 && steady_clock::now() < until);
}
'''
edit("namespace\n{\n// A scheduling hint",clock + support + "\nnamespace\n{\n// A scheduling hint")
edit("void WakePresentation()\n{","void WakePresentation()\n{\n  prepareAt.store(0);")
edit("bool CXboxMP4::WaitWhileIdle()\n{",'''bool CXboxMP4::WaitWhileIdle()
{
  const auto edge = prepareAt.load();
  if (edge)
  {
    const auto left = OmegaCadence::delta(edge, displayBlank());
    if (left <= 0 || left > 6) return false;
    PictureReady().Wait(std::chrono::milliseconds(left > 1 ? 10 : 3));
    return prepareAt.load() == edge && OmegaCadence::delta(edge, displayBlank()) > 0;
  }''')
edit("  WakePresentation();\n#endif\n#ifndef XODK", "  clearDisplayClock();\n  WakePresentation();\n#endif\n#ifndef XODK")
edit("        WakePresentation();\n        m_firstFrameAfterSeek", "        clearDisplayClock();\n        WakePresentation();\n        m_firstFrameAfterSeek")
edit("    if (!running && (!m_audio || queued >= prebuffer || eof)) {",'''    if (!running && (!m_audio || queued >= prebuffer || eof)) {
      {
        std::lock_guard<std::mutex> lock(p.m_frameLock);
        clearDisplayClock();
        displayClock.begin(start, displayBlank(), xodk_video_get_mode().refresh_hz, !!m_audio);
      }''')
edit("  if (paused || m_pending || m_timed.empty()) return false;",'''  if (paused)
  {
    clearDisplayClock();
    return false;
  }
  if (m_pending || m_timed.empty()) return false;''')
anchor="  const auto wait = m_timed.front()->best_effort_timestamp * unit - now - 0.008;"
edit(anchor,'''  const auto pts = m_timed.front()->best_effort_timestamp * unit;
  const auto blank = displayBlank();
  if (!displayClock.hz)
    displayClock.begin(now, blank, xodk_video_get_mode().refresh_hz, !!m_audio);
  if (displayClock.hz && m_frameRate > 0 && m_frameRate <= displayClock.hz &&
      m_timed.front()->best_effort_timestamp != AV_NOPTS_VALUE &&
      std::isfinite(pts) && std::isfinite(now))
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
''' + anchor)
edit("    PictureReady().Reset();\n    planarIdle.store(m_timed.empty());",'''    swapAt.store(selectedEdge);
    selectedEdge = 0;
    PictureReady().Reset();
    planarIdle.store(m_timed.empty());''')
anchor = "void CWinSystemXboxGL::PresentRenderImpl(bool rendered)\n{"
if w.count(anchor)!=1:
    raise SystemExit("Missing XODK presentation entry point")
w = w.replace(anchor, 'extern "C" void OmegaBeforeVideoSwap(bool);\n'+anchor+'\n  OmegaBeforeVideoSwap(rendered);')
mp.write_text(m)
win.write_text(w)
