// SPDX-License-Identifier: GPL-2.0-or-later
#include "YouTubeProbe.h"
#include <xodk/debug/screen.hpp>
#include <xodk/graphics/video.hpp>
#include <xodk/network/network.hpp>
#include <xodk/runtime/threads.hpp>
#include <cstdio>
#include <future>
#include <mutex>
#include <thread>

namespace xodk::network::nic
{
unsigned NoBufferEvents();
}

namespace
{
using namespace KODI::Xbox::YouTube;
using namespace std::chrono;
using xodk::debug::screen::Print;

void Report(const char* stage, unsigned step, unsigned bytes, unsigned elapsed)
{
  const auto empty = xodk::network::nic::NoBufferEvents();
  Print("%s %u bytes=%u ms=%u no-buffer=%u\n", stage, step, bytes, elapsed, empty);
  if (auto* file = std::fopen("D:\\ranges.log", "a"))
  {
    std::fprintf(file, "%s %u bytes=%u ms=%u no-buffer=%u\n", stage, step, bytes, elapsed, empty);
    std::fclose(file);
  }
}

void Exercise()
{
  const auto start = steady_clock::now();
  const auto elapsed = [&] {
    return static_cast<unsigned>(duration_cast<milliseconds>(steady_clock::now() - start).count());
  };
  unsigned step = 0, total = 0;
  try
  {
    Session session;
    std::string title;
    const auto formats = Player(session.settings, "IAkj32VPcUE", title);
    const auto video = Select(formats, 136, "video/mp4; codecs=\"avc1.", 512u << 20);
    const auto audio = Select(formats, 140, "audio/mp4; codecs=\"mp4a.", 256u << 20);
    std::mutex transfer;
    for (; step < 48 && elapsed() < 70000; ++step)
    {
      auto get = [&](const Source& track, unsigned bytes) {
        std::unique_lock lock(transfer, std::defer_lock);
#if SERIAL_RANGES
        using namespace xodk::runtime::threads;
        (void)SetCurrentThreadPriority(Priority::ABOVE_NORMAL);
        lock.lock();
#endif
        return Range(track, session.settings, step * bytes, bytes).size();
      };
      auto reader = std::async(std::launch::async, [&] { return get(audio, 48 * 1024); });
      total += get(video, 192 * 1024);
      total += reader.get();
      Report("pair", step + 1, total, elapsed());
      std::this_thread::sleep_for(milliseconds(100));
    }
    Report(step == 48 ? "complete" : "limit", step, total, elapsed());
  }
  catch (const std::exception&)
  {
    Report("failed", step, total, elapsed());
  }
}
} // namespace

int main()
{
  if (!xodk::graphics::video::SetMode(640, 480, 32, 0))
    return 1;
  const auto rc = xodk::network::Initialize(nullptr);
  if (rc != xodk::network::InitializeResult::SUCCESS)
  {
    Print("Network: %s\n", xodk::network::DescribeInitializeResult(rc));
    return 1;
  }
  Report(SERIAL_RANGES ? "serial" : "parallel", LOAD_CPU, 0, 0);
#if LOAD_CPU
  std::atomic_bool busy{true};
  auto work = [&] {
    while (busy.load(std::memory_order_relaxed))
      __asm__ volatile("nop");
  };
  std::thread a(work), b(work);
#endif
  Exercise();
#if LOAD_CPU
  busy = false;
  a.join();
  b.join();
#endif
  for (;;)
    std::this_thread::sleep_for(seconds(1));
}
