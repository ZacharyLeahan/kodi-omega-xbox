// SPDX-License-Identifier: GPL-2.0-or-later
#include "XboxCadence.h"
#include <cassert>
#include <cstdio>
#include <limits>

int main()
{
  using namespace std::chrono_literals;
  using Watch = OmegaCadence::HandoffWatch;
  Watch guard;
  const auto start = Watch::Clock::time_point{};
  const unsigned maxCount = std::numeric_limits<unsigned>::max();

  // The first due observation can be at clock epoch zero.
  assert(!guard.expired(start, 0, true));
  assert(!guard.expired(start + 4s, 0, true));
  assert(guard.expired(start + 4s + 1ms, 0, true));
  // Pausing, seeking and leaving the blocked state all cancel the interval.
  guard.reset();
  assert(!guard.expired(start + 1h, 0, true));
  assert(!guard.expired(start + 1h + 3s, 0, false));
  // A future PTS is allowed to stay queued indefinitely.
  assert(!guard.expired(start + 2h, 0, false));
  assert(!guard.expired(start + 3h, 0, true));
  assert(!guard.expired(start + 3h + 4s, 0, true));
  // Progress also restarts the interval, including unsigned wrap.
  assert(!guard.expired(start + 3h + 5s, maxCount, true));
  assert(!guard.expired(start + 3h + 8s, 0, true));
  assert(!guard.expired(start + 3h + 12s, 0, true));
  assert(guard.expired(start + 3h + 12s + 1ms, 0, true));
  std::puts("PASS bounded handoff, future PTS, resets and progress");
}
