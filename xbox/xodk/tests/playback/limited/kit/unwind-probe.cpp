// SPDX-License-Identifier: GPL-2.0-or-later
// Separate translation unit, Xbox test builds only.
struct ProbeUnwind
{
  int& count;
  ~ProbeUnwind() { ++count; }
};

[[gnu::noinline]] static void ThrowInner(int& count, int value)
{
  ProbeUnwind inner{count};
  throw value;
}

[[gnu::noinline]] void OmegaUnwindProbe(int& count, int value)
{
  ProbeUnwind outer{count};
  try
  {
    ThrowInner(count, value);
  }
  catch (int received)
  {
    if (received == value && count == 1)
      count += 10;
    throw;
  }
}
