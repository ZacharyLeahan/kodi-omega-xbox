// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include <cstdio>
#include <mutex>
#include <runtime/kernel/kernel.h>
// Diagnostic only. Single event per record. Persist edges even if the next join never returns.
inline void life(const char* tag, const void* owner, long a=0, long b=0)
{
  static std::mutex write;
  std::lock_guard<std::mutex> lock(write);
  if (auto* file=std::fopen("Q:\\life.log","ab"))
  {
    std::fprintf(file,"%lu %p %p %s %ld %ld\n",
                 static_cast<unsigned long>(KeQueryInterruptTime()/10000),
                 static_cast<void*>(KeGetCurrentThread()), owner, tag, a,b);
    std::fclose(file);
  }
}
struct LifeExit
{
  const char* tag;
  const void* owner;
  ~LifeExit(){life(tag, owner);}
};
