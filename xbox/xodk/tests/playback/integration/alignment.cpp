// SPDX-License-Identifier: GPL-2.0-or-later
// Verify alignment on the actual staged reader. The odd-sized stress fixture
// intentionally selects the single-byte fallback even after the alignment edit.
#include "DiskAhead.h"
#include <array>
#include <cassert>
#include <cstdio>

struct Drive
{
  static constexpr int64_t Size = (int64_t(1) << 33) + 7159;
  int64_t cursor{};
  size_t reads{}, aligned{}, partial{}, recovery{}, tail{};
  static uint8_t sample(int64_t n) { return uint8_t(n + (n >> 12) + (n >> 32)); }

  int64_t Seek(int64_t pos, int whence)
  {
    assert(whence == SEEK_SET && pos >= 0 && pos <= Size);
    return cursor = pos;
  }

  int64_t Read(uint8_t* dst, size_t bytes)
  {
    assert(bytes && int64_t(bytes) <= Size - cursor);
    const auto low = size_t(cursor) & 4095;
    assert((reinterpret_cast<uintptr_t>(dst) & 4095) == low);
    if (cursor + int64_t(bytes) == Size)
      ++tail;
    else if (low)
    {
      assert(bytes == 4096 - low);
      ++recovery;
    }
    else
    {
      assert(!(bytes & 4095));
      ++aligned;
    }
    // Exercise cursor recovery after an unaligned positive short read.
    if (++reads % 7 == 0 && bytes > 2039)
    {
      bytes = 2039;
      ++partial;
    }
    for (size_t i = 0; i < bytes; ++i)
      dst[i] = sample(cursor++);
    return int64_t(bytes);
  }
};

template<class Ring>
void check(size_t distance)
{
  Drive drive;
  {
    Ring ring(drive, Drive::Size);
    std::array<uint8_t, 65537> data;
    auto consume = [&](int64_t pos, size_t count) {
      while (count)
      {
        auto n = ring.Read(data.data(), int(std::min(data.size(), count)));
        assert(n > 0 && size_t(n) <= count);
        for (int i = 0; i < n; ++i)
          assert(data[i] == Drive::sample(pos++));
        count -= size_t(n);
      }
    };
    consume(0, distance);
    for (auto low : {1, 2038, 4095, 0})
    {
      const auto pos = (int64_t(1) << 32) + low;
      assert(ring.Seek(pos, SEEK_SET) == pos);
      consume(pos, 74921);
      assert(ring.Seek(111, SEEK_CUR) == pos + 75032);
      consume(pos + 75032, 9021);
    }
    assert(ring.Seek(-8201, SEEK_END) == Drive::Size - 8201);
    consume(Drive::Size - 8201, 8201);
    assert(ring.Read(data.data(), 1) == 0);
  }
  assert(drive.aligned && drive.recovery && drive.partial && drive.tail);
}

int main()
{
  check<DiskAhead<Drive, 32768, 8192>>(256 * 1024);
  check<DiskAhead<Drive>>(10 * 1024 * 1024);
  std::puts("PASS 4 KiB alignment, wraps, short reads, 64-bit seeks and EOF");
}
