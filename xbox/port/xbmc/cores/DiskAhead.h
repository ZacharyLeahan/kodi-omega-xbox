// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once

#include <algorithm>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <memory>
#include <mutex>
#include <thread>
#ifdef XODK
#include <xodk/runtime/threads.h>
#endif

// One FFmpeg AVIO consumer, one disk producer. Seek invalidates unpublished
// I/O by generation. Never race CFile::Seek against a disk read, including
// the first read of the movie or the last read when closing.
template<class File, size_t Capacity = 4 * 1024 * 1024, size_t Chunk = 128 * 1024>
class DiskAhead
{
  static_assert(Chunk > 0 && Capacity >= 2 * Chunk);
  File& m_file;
  const int64_t m_size;
  // Keep FATX offsets and target addresses aligned on the long run.
  // The first tiny read following a random seek reaches the next page.
  // This still uses the buffered file and preserves the trailing short read.
  static constexpr size_t Page = (Capacity % 4096 == 0 && Chunk % 4096 == 0) ? 4096 : 1;
  std::unique_ptr<uint8_t[]> m_storage{new uint8_t[Capacity + Page - 1]};
  uint8_t* const m_bytes{reinterpret_cast<uint8_t*>(
      (reinterpret_cast<uintptr_t>(m_storage.get()) + Page - 1) & ~uintptr_t(Page - 1))};
  std::mutex m_mutex;
  std::condition_variable m_ready, m_room;
  int64_t m_position{};
  size_t m_first{}, m_used{};
  unsigned m_generation{};
  bool m_stop{}, m_error{};
  std::thread m_worker;

  void Consume(size_t n)
  {
    m_first = (m_first + n) % Capacity;
    m_used -= n;
    m_position += n;
    m_room.notify_one();
  }

  void Produce()
  {
#ifdef XODK
    xodk_runtime_name_current_thread("Omega disk reader");
    xodk_runtime_set_current_thread_priority(XODK_RUNTIME_THREAD_PRIORITY_ABOVE_NORMAL);
#endif
    int64_t fileAt = 0;
    std::unique_lock<std::mutex> lock(m_mutex);
    for (;;)
    {
      m_room.wait(lock, [this] {
        return m_stop || (!m_error && m_position + int64_t(m_used) < m_size &&
                          Capacity - m_used >= Chunk);
      });
      if (m_stop) return;
      const auto generation = m_generation;
      const auto offset = m_position + int64_t(m_used);
      const auto tail = (m_first + m_used) % Capacity;
      const size_t piece = offset % Page ? Page - size_t(offset % Page) : Chunk;
      const auto count = size_t(std::min<int64_t>(m_size - offset, std::min(piece, Capacity - tail)));
      lock.unlock();

      // Only this thread touches the file. No data in the reserved region
      // becomes readable until the generation is rechecked under m_mutex.
      int64_t got = -1;
      try
      {
        if (fileAt == offset || m_file.Seek(offset, SEEK_SET) == offset)
          got = m_file.Read(m_bytes + tail, count);
      }
      catch (...)
      {
        got = -1;
      }
      fileAt = (got > 0 && got <= int64_t(count)) ? offset + got : -1;
      lock.lock();
      if (generation != m_generation) continue;
      if (fileAt < 0) m_error = true;
      else m_used += size_t(got);
      m_ready.notify_one();
    }
  }

public:
  DiskAhead(File& file, int64_t length)
    : m_file(file), m_size(length), m_worker([this] { Produce(); })
  {
  }

  ~DiskAhead()
  {
    {
      std::lock_guard<std::mutex> lock(m_mutex);
      m_stop = true;
    }
    m_room.notify_one();
    m_worker.join();
  }

  int64_t Size() const { return m_size; }

  int Read(uint8_t* data, int size)
  {
    if (size <= 0) return 0;
    std::unique_lock<std::mutex> lock(m_mutex);
    m_ready.wait(lock, [this] { return m_used || m_error || m_position == m_size; });
    if (!m_used) return m_error ? -1 : 0;
    const size_t n = std::min(m_used, size_t(size));
    const size_t first = std::min(n, Capacity - m_first);
    std::memcpy(data, m_bytes + m_first, first);
    if (first < n) std::memcpy(data + first, m_bytes, n - first);
    Consume(n);
    return int(n);
  }

  int64_t Seek(int64_t offset, int origin)
  {
    std::lock_guard<std::mutex> lock(m_mutex);
    const int64_t base = origin == SEEK_CUR ? m_position : origin == SEEK_END ? m_size : 0;
    if ((origin != SEEK_SET && origin != SEEK_CUR && origin != SEEK_END) ||
        offset < -base || offset > m_size - base)
      return -1;
    const auto target = base + offset;
    if (target >= m_position && target - m_position <= int64_t(m_used) && !m_error)
      Consume(size_t(target - m_position));
    else
    {
      ++m_generation;
      m_first = size_t(target % Page);
      m_used = 0;
      m_position = target;
      m_error = false;
      m_room.notify_one();
    }
    return m_position;
  }
};
