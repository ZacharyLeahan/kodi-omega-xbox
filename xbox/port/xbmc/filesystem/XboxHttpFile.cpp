// SPDX-License-Identifier: GPL-2.0-or-later
#include "XboxHttpFile.h"
#if defined(KODI_XODK_APPLICATION) && defined(KODI_XBOX_FFMPEG)
#include "Jellyfin.h"
#include "Invidious.h"
#endif

#include "URL.h"

#include <algorithm>
#include <charconv>
#include <cstring>

#include <netdb.h>
#include <sys/socket.h>
#include <unistd.h>

#if defined(KODI_XODK_LAN_BATCH)
#include <cerrno>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <thread>

#include <arpa/inet.h>
#include <poll.h>
#include <xodk/runtime/memory.h>
#include <xodk/runtime/threads.h>
#endif

namespace XFILE
{
#if defined(KODI_XODK_LAN_BATCH)
namespace
{
bool UseReadAhead(const CURL& url)
{
  // Only the direct, private IPv4 movie route on upgraded hardware. Keep
  // internet sources, resolver URLs, metadata and music on the existing path.
  const auto& file = url.GetFileName();
  if (file.size() < 4 || (file.compare(file.size() - 4, 4, ".mp4") != 0 &&
                          file.compare(file.size() - 4, 4, ".mpg") != 0))
    return false;
  unsigned char ip[4]{};
  return inet_pton(AF_INET, url.GetHostName().c_str(), ip) == 1 &&
         (ip[0] == 10 || (ip[0] == 172 && ip[1] >= 16 && ip[1] < 32) ||
          (ip[0] == 192 && ip[1] == 168)) &&
         xodk_runtime_get_total_memory_bytes() >= 96u * 1024 * 1024;
}
} // namespace

// One socket and one worker per active movie. The worker owns recv until
// joined. Only Read/Seek advance the public position. Never close a descriptor
// while the worker may still be using it, even on a seek during a stalled GET.
struct CXboxHttpFile::ReadAhead
{
  static constexpr size_t Capacity = 2048 * 1024;
  static constexpr size_t Chunk = 32 * 1024;
  std::unique_ptr<unsigned char[]> data{new unsigned char[Capacity]};
  std::mutex mutex;
  std::condition_variable readable, writable;
  size_t head{}, used{};
  bool stop{}, done{}, waiting{};
  std::thread worker;

  ReadAhead(int fd, int64_t remaining)
    : worker([this, fd, remaining] {
        xodk_runtime_name_current_thread("Omega LAN movie");
        xodk_runtime_set_current_thread_priority(XODK_RUNTIME_THREAD_PRIORITY_NORMAL);
        Receive(fd, remaining);
      })
  {
  }

  ~ReadAhead()
  {
    {
      std::lock_guard<std::mutex> guard(mutex);
      stop = true;
    }
    writable.notify_one();
    worker.join();
  }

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

  void Receive(int fd, int64_t remaining)
  {
    const int timeout = 32;
    const int mode = setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout)) == 0
                         ? 0 : MSG_DONTWAIT;
    bool small = false;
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
      const bool batch = small && used >= Reserve;
      // The only producer owns the unpublished tail. Consumers may advance
      // head, but used shrinks by the same amount. Neither action moves tail.
      guard.unlock();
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

  bool Skip(int64_t count)
  {
    std::lock_guard<std::mutex> guard(mutex);
    if (count < 0 || count > static_cast<int64_t>(used))
      return false;
    Consume(static_cast<size_t>(count));
    return true;
  }

  ssize_t Read(void* dst, size_t bytes)
  {
    std::unique_lock<std::mutex> guard(mutex);
    readable.wait(guard, [this] { return used || done; });
    if (!used)
      return -1; // Premature EOF or a socket error. Reopen at the consumer position.
    const size_t count = std::min(bytes, used);
    const size_t first = std::min(count, Capacity - head);
    std::memcpy(dst, data.get() + head, first);
    if (count > first)
      std::memcpy(static_cast<unsigned char*>(dst) + first, data.get(), count - first);
    Consume(count);
    return static_cast<ssize_t>(count);
  }
};
#else
// Keep one object layout across XODK builds, even when only recv is used.
struct CXboxHttpFile::ReadAhead
{
};
#endif

CXboxHttpFile::CXboxHttpFile() = default;

CXboxHttpFile::~CXboxHttpFile()
{
  Close();
}

bool CXboxHttpFile::Open(const CURL& url)
{
  Close();
  m_host = url.GetHostName();
  m_port = url.GetPort() ? url.GetPort() : 80;
  m_target = "/" + url.GetFileName() + url.GetOptions();
#if defined(KODI_XODK_APPLICATION) && defined(KODI_XBOX_FFMPEG)
  if (m_host == "invidious.invalid" &&
      (!url.GetOptions().empty() || !KODI::Xbox::Invidious::Resolve(
           url.GetFileName(), m_host, m_port, m_target)))
    return false;
  if (m_host == "jellyfin.invalid" &&
      (!url.GetOptions().empty() || !KODI::Xbox::Jellyfin::Resolve(
           url.GetFileName(), m_host, m_port, m_target, m_auth)))
    return false;
#endif
  if (m_host.empty() || m_host.find_first_of(" \r\n") != std::string::npos ||
      m_target.find_first_of(" \r\n") != std::string::npos)
    return false;
#if defined(KODI_XODK_LAN_BATCH)
  m_buffered = UseReadAhead(url);
#endif
  return Request(0);
}

bool CXboxHttpFile::ProbeContentType(const CURL& url, std::string& type)
{
  CXboxHttpFile file;
  type.clear();
  if (!file.Open(url))
    return false;
  type = file.m_contentType;
  return !type.empty();
}

bool CXboxHttpFile::Exists(const CURL& url)
{
  CXboxHttpFile probe;
  return probe.Open(url);
}

int CXboxHttpFile::Stat(const CURL& url, struct __stat64* out)
{
  CXboxHttpFile probe;
  if (!probe.Open(url))
    return -1;
  *out = {};
  out->st_mode = S_IFREG;
  out->st_size = probe.GetLength();
  return 0;
}

int64_t CXboxHttpFile::GetPosition()
{
  return m_position;
}

int64_t CXboxHttpFile::GetLength()
{
  return m_length;
}

void CXboxHttpFile::Close()
{
  Disconnect();
  m_auth.clear();
  m_length = -1;
  m_position = 0;
}

int64_t CXboxHttpFile::Seek(int64_t offset, int origin)
{
  if (m_length < 0)
    return -1;
  const int64_t base = origin == SEEK_SET   ? 0
                       : origin == SEEK_CUR ? m_position
                       : origin == SEEK_END ? m_length
                                            : -1;
  if (base < 0 || offset < -base || offset > m_length - base)
    return -1;
  if (m_position != base + offset)
  {
#if defined(KODI_XODK_LAN_BATCH)
    if (!m_ahead || !m_ahead->Skip(base + offset - m_position))
#endif
      Disconnect();
  }
  return m_position = base + offset;
}

ssize_t CXboxHttpFile::Read(void* dst, size_t size)
{
  if (m_length < 0)
    return -1;
  if (!size || m_position == m_length)
    return 0;
  if (m_fd < 0 && !Request(m_position))
    return -1;
  size = std::min<int64_t>(size, m_length - m_position);
  ssize_t count;
  if (!m_pending.empty())
  {
    count = std::min(size, m_pending.size());
    memcpy(dst, m_pending.data(), count);
    m_pending.erase(0, count);
  }
  else
#if defined(KODI_XODK_LAN_BATCH)
  {
    // Start lazily. Content-type probes and small tail/index reads should
    // not create a thread or reserve a movie-sized buffer.
    if (m_buffered && !m_ahead && m_length - m_position >= 128 * 1024 &&
        xodk_runtime_get_available_memory_bytes() > 8 * 1024 * 1024)
    {
      try
      {
        m_ahead = std::make_unique<ReadAhead>(m_fd, m_length - m_position);
      }
      catch (const std::exception&)
      {
        m_buffered = false; // Allocation or thread creation failed.
      }
    }
    count = m_ahead ? m_ahead->Read(dst, size) : recv(m_fd, dst, size, 0);
  }
#else
    count = recv(m_fd, dst, size, 0);
#endif
  if (count <= 0)
  {
    Disconnect();
    return -1;
  }
  m_position += count;
  return count;
}

void CXboxHttpFile::Disconnect()
{
  m_ahead.reset();
  if (m_fd >= 0)
    close(m_fd);
  m_fd = -1;
  m_pending.clear();
}

bool CXboxHttpFile::Number(std::string_view text, int64_t& value)
{
  if (text.empty())
    return false;
  auto result = std::from_chars(text.data(), text.data() + text.size(), value);
  return result.ec == std::errc{} && result.ptr == text.data() + text.size() && value >= 0;
}

bool CXboxHttpFile::Request(int64_t start)
{
  if (ConnectAndReadHeaders(start))
    return true;
  Disconnect();
  return false;
}

bool CXboxHttpFile::ConnectAndReadHeaders(int64_t start)
{
  addrinfo hints{}, *result = nullptr;
  hints.ai_family = AF_INET;
  hints.ai_socktype = SOCK_STREAM;
  if (getaddrinfo(m_host.c_str(), std::to_string(m_port).c_str(), &hints, &result))
    return false;
  m_fd = socket(result->ai_family, result->ai_socktype, result->ai_protocol);
  int timeout = 8000;
  if (m_fd >= 0)
  {
    setsockopt(m_fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
    setsockopt(m_fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout));
  }
  const bool connected = m_fd >= 0 && connect(m_fd, result->ai_addr, result->ai_addrlen) == 0;
  freeaddrinfo(result);
  if (!connected)
    return false;
  const std::string request =
      "GET " + m_target + " HTTP/1.1\r\nHost: " + m_host + ":" + std::to_string(m_port) +
      "\r\n" + m_auth + "Connection: close\r\nAccept-Encoding: identity\r\nRange: bytes=" +
      std::to_string(start) + "-\r\n\r\n";
  for (size_t sent = 0; sent < request.size();)
  {
    const auto n = send(m_fd, request.data() + sent, request.size() - sent, 0);
    if (n <= 0)
      return false;
    sent += n;
  }
  std::string headers;
  size_t end;
  while ((end = headers.find("\r\n\r\n")) == std::string::npos)
  {
    char block[1024];
    const auto n = recv(m_fd, block, sizeof(block), 0);
    if (n <= 0 || headers.size() >= 16384)
      return false;
    headers.append(block, n);
  }
  m_pending = headers.substr(end + 4);
  headers.resize(end + 2);
  for (char& c : headers)
    if (c >= 'A' && c <= 'Z')
      c += 'a' - 'A';
  const size_t statusEnd = headers.find("\r\n");
  const auto status = headers.substr(0, statusEnd);
  auto begins = [](std::string_view text, std::string_view prefix)
  { return text.substr(0, prefix.size()) == prefix; };
  const bool partial = begins(status, "http/1.1 206 ") || begins(status, "http/1.0 206 ");
  if (!partial && (start || (!begins(status, "http/1.1 200 ") && !begins(status, "http/1.0 200 "))))
    return false;
  auto field = [&](const char* key) -> std::string_view
  {
    auto i = headers.find(key);
    if (i == std::string::npos)
      return {};
    i += strlen(key);
    i = headers.find_first_not_of(" \t", i);
    if (i == std::string::npos)
      return {};
    return std::string_view(headers).substr(i, headers.find("\r\n", i) - i);
  };
  const auto encoding = field("\r\ncontent-encoding:");
  if (!field("\r\ntransfer-encoding:").empty() || (!encoding.empty() && encoding != "identity"))
    return false;
  int64_t length;
  if (!Number(field("\r\ncontent-length:"), length))
    return false;
  int64_t total = length;
  if (partial)
  {
    auto range = field("\r\ncontent-range:");
    if (!begins(range, "bytes "))
      return false;
    range.remove_prefix(6);
    const auto dash = range.find('-'), slash = range.find('/');
    int64_t first, last;
    if (dash == range.npos || slash == range.npos || dash >= slash ||
        !Number(range.substr(0, dash), first) ||
        !Number(range.substr(dash + 1, slash - dash - 1), last) ||
        !Number(range.substr(slash + 1), total) || first != start || last != total - 1 ||
        total <= start || total - start != length)
      return false;
  }
  if (m_length >= 0 && total != m_length)
    return false;
  auto contentType = field("\r\ncontent-type:");
  m_contentType = std::string(contentType.substr(0, contentType.find(';')));
  m_length = total;
  return true;
}
} // namespace XFILE
