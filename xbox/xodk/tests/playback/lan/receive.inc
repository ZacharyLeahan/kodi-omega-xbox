  // The TCP worker owns this descriptor until Disconnect joins and closes it.
  // XODK accepts an integer SO_RCVTIMEO in milliseconds. A blocking recv waits
  // for one segment and drains immediately available ones in the same call.
  // A short timeout is only a cancellation point, not a stream failure.
  ssize_t Fetch(int fd, unsigned char* dst, size_t length, int mode)
  {
    using Clock = std::chrono::steady_clock;
    ssize_t n = recv(fd, dst, length, mode);
    if (n >= 0 || (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR))
      return n;

    // Fall back to the original nonblocking path after a quiet period or
    // if the socket cannot be given a short timeout. Bound the total silence
    // and never busy-loop on a hangup reported by poll.
    const auto deadline = Clock::now() + std::chrono::seconds(8);
    for (;;)
    {
      {
        std::lock_guard<std::mutex> check(mutex);
        if (stop)
          return -1;
      }
      pollfd input{fd, POLLIN, 0};
      if (poll(&input, 1, 32) < 0 && errno != EINTR)
        return -1;
      n = recv(fd, dst, length, MSG_DONTWAIT);
      if (n >= 0 || (errno != EAGAIN && errno != EWOULDBLOCK && errno != EINTR))
        return n;
      if ((input.revents & (POLLERR | POLLHUP | POLLNVAL)) || Clock::now() >= deadline)
        return -1;
    }
  }

  static constexpr size_t Resume = 128 * 1024;
  static constexpr size_t Reserve = 128 * 1024;
  static constexpr bool Coalesce = @COALESCE@;
  static constexpr bool Background = @BACKGROUND@;

  void Receive(int fd, int64_t remaining)
  {
    const int timeout = 32;
    const int mode = setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) == 0
                         ? 0 : MSG_DONTWAIT;
    bool small = false;
    bool background = false;
    std::unique_lock<std::mutex> guard(mutex);
    while (remaining > 0 && !stop)
    {
      if (Capacity - used < Chunk)
      {
        // Wake once for a burst, rather than for every small consumer read.
        waiting = true;
        writable.wait(guard, [this] { return stop || Capacity - used >= Resume; });
        waiting = false;
        if (stop)
          break;
        small = false;
      }
      const size_t tail = (head + used) % Capacity;
      const size_t length = std::min<int64_t>(std::min(Chunk, Capacity - tail), remaining);
      const bool batch = Coalesce && small && used >= Reserve;
      const bool defer = Background && (background ? used >= Reserve : used >= 4 * Reserve);
      // The only producer owns the unpublished tail. Consumers may advance
      // head, but used shrinks by the same amount. Neither action moves tail.
      guard.unlock();
      if (background != defer)
      {
        background = defer;
        xodk_runtime_set_current_thread_priority(background ? XODK_RUNTIME_THREAD_PRIORITY_LOWEST
                                                           : XODK_RUNTIME_THREAD_PRIORITY_NORMAL);
      }
      // At 100 Mbit/s two milliseconds are at most 25 kB, below one
      // 32 KiB read. Do not delay startup, the first read after backpressure,
      // or the consumer's access to any already received bytes.
      if (batch)
        std::this_thread::sleep_for(std::chrono::milliseconds(2));
      const ssize_t n = Fetch(fd, data.get() + tail, length, mode);
      guard.lock();
      if (n <= 0 || stop)
        break;
      small = static_cast<size_t>(n) < length;
      const bool empty = !used;
      used += static_cast<size_t>(n);
      remaining -= n;
      if (empty)
        readable.notify_one();
    }
    done = true;
    if (!used)
      readable.notify_one();
  }

  void Consume(size_t bytes)
  {
    head = (head + bytes) % Capacity;
    used -= bytes;
    if (waiting && Capacity - used >= Resume)
    {
      waiting = false;
      writable.notify_one();
    }
  }
