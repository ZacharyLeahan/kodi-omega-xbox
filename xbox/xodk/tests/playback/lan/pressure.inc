  // Protect the prebuffer when the decoder has no spare cycles. Two SDK
  // counters sampled by the consumer avoid a worker timer or wake thread.
  // All fields are initialized before the worker and used under mutex.
  xodk::console::system::ProcessorTimes sample{xodk::console::system::GetProcessorTimes()};
  bool limited{}, urgent{true};
  size_t credit{};
  bool AllowFetch() const { return !limited || urgent || credit != 0; }

  void UpdateLoad()
  {
    const auto now = xodk::console::system::GetProcessorTimes();
    const uint32_t elapsed = now.elapsedMilliseconds - sample.elapsedMilliseconds;
    if (elapsed >= 128)
    {
      const uint32_t idle = now.idleMilliseconds - sample.idleMilliseconds;
      // Ignore stale samples (pause, seek, or a gap between reads), and
      // hysteretically enter/leave at roughly 98 and 94 percent CPU busy.
      if (elapsed > 500 || idle >= elapsed / 16)
        limited = false;
      else if (idle <= elapsed / 50)
        limited = true;
      sample = now;
      credit = 2 * Chunk;
    }
    // Lack of data takes priority over saving CPU. Refill promptly and
    // without a rate cap until at least 768 KiB have been published.
    if (used <= 256 * 1024)
      urgent = true;
  }
