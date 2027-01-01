// SPDX-License-Identifier: GPL-2.0-or-later
#include "XboxCadence.h"
#include <algorithm>
#include <cassert>
#include <cstdio>
using OmegaCadence::Timeline;
using OmegaCadence::delta;

void fixed(int fps, int refresh)
{
  Timeline t;
  const uint32_t start = 0xffffffebu;
  const double base = 10000.0;
  t.begin(base, start, refresh, true);
  uint32_t previous = 0;
  int shortHolds = 0;
  for (int i = 0; i <= fps * 600; ++i)
  {
    const double pts = base + std::round(1e6 * i / fps) / 1e6;
    const auto due = t.edge(pts);
    const int expected = (2 * refresh * i + fps) / (2 * fps);
    assert(delta(due, start) == 3 + expected);
    if (i)
    {
      const int gap = delta(due, previous);
      assert(gap == refresh / fps || gap == (refresh + fps - 1) / fps);
      shortHolds += gap == refresh / fps;
    }
    previous = due;
    // The clock jitters by +/-10ms. Brief late GUI service cannot permanently
    // offset later frames. After half the clip simulate 4 extra missed edges.
    const auto actual = expected + 1 + (i == fps * 300 ? 4 : 0);
    const double master = base + double(actual) / refresh + (i & 1 ? .010 : -.010);
    t.discipline(master, start + actual);
  }
  assert(delta(previous, start) == 3 + refresh * 600);
  std::printf("%d Hz %d fps exact 10 min, short holds %d, wrap and 4-edge stall passed\n", refresh, fps, shortHolds);
}

void drift(double realHz)
{
  Timeline t;
  t.begin(0, 0, 60, true);
  int maxError = 0;
  uint32_t previous=0;
  int corrections=0;
  for(int i=0;i<30*600;++i)
  {
    const double pts = double(i) / 30;
    const int blank = int(pts * realHz) + 1;
    const auto due = t.edge(pts);
    if(i)
      assert(delta(due, previous) >= 1 && delta(due, previous) <= 3);
    previous = due;
    const int error = delta(due, 3u + static_cast<uint32_t>(std::round(pts * realHz)));
    maxError = std::max(maxError, std::abs(error));
    const auto anchor = t.anchor;
    const double clock = blank / realHz + (i % 2 ? .006 : -.010);
    t.discipline(clock, blank);
    corrections += t.anchor != anchor;
  }
  assert(maxError <= 3 && corrections >= 33 && corrections <= 38);
  std::printf("%.3f Hz adaptive 10 min, %d corrections, peak %d slots\n", realHz, corrections, maxError);
}

int main()
{
  for (int fps : {24,25,30}) fixed(fps,60);
  fixed(25,50);
  drift(59.94);
  drift(60.06);
  Timeline t;
  t.begin(200.0, 1000, 60, true);
  assert(t.edge(200.0) == 1003);
  t.discipline(200.0, 1150);
  assert(t.edge(200.0) == 1153);
  t.begin(100.0, 3000, 60, false);
  assert(t.edge(100.0) == 3001);
  t.begin(0,100,0,true);
  assert(t.hz == 0);
  puts("PASS rebase, seek, no-audio lead and unsupported-mode fallback");
}
