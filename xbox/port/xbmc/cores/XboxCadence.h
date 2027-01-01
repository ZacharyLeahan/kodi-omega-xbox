// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <chrono>
#include <cstdint>
#include <cmath>

// No wall-clock increments per picture. A decoded PTS chooses one absolute
// display edge. A missed edge never changes any future target by itself.
namespace OmegaCadence
{
inline int delta(uint32_t lhs, uint32_t rhs)
{
  return static_cast<int32_t>(lhs - rhs);
}

// Worker only. A moving media clock need not mean that the renderer is
// consuming pictures. Count uninterrupted waits for a picture already due.
class HandoffWatch
{
public:
  using Clock = std::chrono::steady_clock;

  void reset() { m_armed = false; }

  bool expired(Clock::time_point now, unsigned presented, bool due)
  {
    if (!due || !m_armed || presented != m_presented)
    {
      m_armed = due;
      m_presented = presented;
      m_since = now;
      return false;
    }
    return now - m_since > std::chrono::seconds(4);
  }

private:
  Clock::time_point m_since{};
  unsigned m_presented{};
  bool m_armed{};
};

struct Timeline
{
  uint32_t anchor{};
  double origin{};
  int hz{}, lead{}, streak{};

  void begin(double seconds, uint32_t blank, int refresh, bool hasAudio)
  {
    hz = refresh == 50 || refresh == 60 ? refresh : 0;
    lead = hasAudio ? 3 : 1;
    anchor = blank + lead;
    origin = seconds;
    streak = 0;
  }

  uint32_t edge(double seconds) const
  {
    // Tiny bias selects a consistent side for 24 Hz half-frame ties even
    // after source PTS have been rounded to integer microseconds.
    return anchor + static_cast<uint32_t>(
        static_cast<int64_t>(std::floor((seconds - origin) * hz + 0.5001)));
  }

  // Invoke at most once per picture. Compare the running master clock to
  // the display epoch, never the time a late draw actually completed.
  void discipline(double master, uint32_t blank)
  {
    const int error = delta(edge(master), blank + lead);
    if (error > 6 || error < -6)
    {
      anchor -= error;
      streak = 0;
      return;
    }
    if (error >= 2)
      streak = streak < 0 ? 1 : streak + 1;
    else if (error <= -2)
      streak = streak > 0 ? -1 : streak - 1;
    else
      streak = 0;
    if (streak >= 12 || streak <= -12)
    {
      anchor += streak > 0 ? -1 : 1;
      streak = 0;
    }
  }
};
} // namespace OmegaCadence
