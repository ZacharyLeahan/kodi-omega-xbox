# SPDX-License-Identifier: GPL-2.0-or-later
"""Isolated YouTube measurement. Bound and serialize each adaptive range."""
import argparse
from pathlib import Path

def one(t, old, new):
    if t.count(old)!=1:
        raise ValueError('unexpected source anchor: '+old[:35])
    return t.replace(old,new)

def generate(t, mode):
    if mode=='control':
        return t
    if mode not in ('meter','wide'):
        raise ValueError(mode)
    cap = 512 if mode=='wide' else 192
    t=one(t, '#include <future>', '#include <future>\n#include <chrono>')
    t=one(t, 'struct Lane\n{', r'''// Only the range worker writes io. Only the decoder thread writes consumer.
struct LaneCost
{
  using Clock = std::chrono::steady_clock;
  unsigned n{}, elapsed{}, worst{};
  void record(Clock::time_point t)
  {
    unsigned us = static_cast<unsigned>(
        std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - t).count());
    ++n;
    elapsed += us;
    worst = std::max(worst, us);
  }
};

struct Lane
{
  // A foreground download and its successor for this lane never overlap.
  struct { LaneCost range, lock; } io;
  struct { LaneCost sync, wait, setup, launch; } consumer;
  static constexpr size_t capKiB = '''+str(cap)+''';
  using Clock = LaneCost::Clock;''')
    t=one(t, '''    if (next.valid())
      next.wait();
  }''',r'''    if (next.valid())
      next.wait();
    // No output during reads. Only numeric fields, after worker completion.
    if (auto* f = std::fopen("Q:\\yt-cost.log", "a"))
    {
      std::fprintf(f, "v=%u limit=%u bytes=%u", unsigned(video), unsigned(capKiB), unsigned(received.load()));
      auto emit = [f](const char* key, const LaneCost& c)
      {
        std::fprintf(f, " %s=%u,%u,%u", key, c.n, c.elapsed, c.worst);
      };
      emit("range", io.range);
      emit("lock", io.lock);
      emit("sync", consumer.sync);
      emit("wait", consumer.wait);
      emit("setup", consumer.setup);
      emit("launch", consumer.launch);
      std::fprintf(f, "\n");
      std::fclose(f);
    }
  }''')
    t=one(t, 'std::min<size_t>(192 * 1024, seg.size - data.size())',
          'std::min<size_t>((video && number ? capKiB : 192) * 1024, seg.size - data.size())')
    t=one(t, '      const std::lock_guard lock(transfer);', '''      const auto q = Clock::now();
      const std::lock_guard lock(transfer);
      io.lock.record(q);
      const auto t = Clock::now();''')
    t=one(t, '      received += amount;', '      io.range.record(t);\n      received += amount;')
    t=one(t, '      bytes = next.get();', '''    {
      const auto t = Clock::now();
      bytes = next.get();
      consumer.wait.record(t);
    }''')
    t=one(t, '      bytes = Download(number);', '''      const auto t = Clock::now();
      bytes = Download(number);
      consumer.sync.record(t);''')
    t=one(t, '    run = std::make_unique<Run>(bytes, index.segments[number], video);',
          '''    const auto t = Clock::now();
    run = std::make_unique<Run>(bytes, index.segments[number], video);
    consumer.setup.record(t);''')
    t=one(t, '      next = std::async(std::launch::async,', '''    {
      const auto t = Clock::now();
      next = std::async(std::launch::async,''')
    return one(t, '''        return Download(n);
      });''','''        return Download(n);
      });
      consumer.launch.record(t);
    }''')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('mode',choices=('control','meter','wide'))
    a=p.parse_args()
    source=generate(a.input.read_text(), a.mode)
    with a.output.open('x',newline='\n') as f:
        f.write(source)
