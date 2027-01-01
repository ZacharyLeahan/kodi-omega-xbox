// SPDX-License-Identifier: GPL-2.0-or-later
#include "DiskAhead.h"
#include <atomic>
#include <cassert>
#include <random>
#include <limits>
#include <stdexcept>

using namespace std::chrono_literals;

struct File
{
  int64_t pos{}, size{73001}, truncated{INT64_MAX};
  std::atomic<int> block{0}, busy{0}, fail{0};
  static uint8_t Byte(int64_t p) { return uint8_t(uint64_t(p)*73 + (p >> 8) + (p >> 32)); }
  int64_t Seek(int64_t p, int origin)
  {
    assert(origin == SEEK_SET && p >= 0 && p <= size && !busy++);
    --busy;
    return pos=p;
  }
  int64_t Read(uint8_t* data, size_t len)
  {
    assert(len>0 && !busy++);
#ifdef OMEGA_VERIFY_ALIGNED
    if (len >= 4096) assert(pos%4096 == 0 && uintptr_t(data)%4096 == 0);
#endif
    if (block == 1) {
      block=2;
      while (block == 2) std::this_thread::sleep_for(1ms);
    }
    if (fail.exchange(0)) { --busy; throw std::runtime_error("read"); }
    const int64_t count=std::min<int64_t>(1+pos%233, std::min<int64_t>(len,std::min(size,truncated)-pos));
    for (int64_t i=0;i<count;i++) data[i]=Byte(pos++);
    --busy;
    return count;
  }
};
#ifdef OMEGA_VERIFY_ALIGNED
using Ring=DiskAhead<File, 16384, 4096>;
#else
using Ring=DiskAhead<File, 2039, 333>;
#endif
int main()
{
  for (auto len: {73001LL, 65537LL, 4294967317LL, INT64_MAX-1LL})
  {
    File f;
    f.size=len;
    Ring d(f,len);
    uint8_t data[683];
    int64_t pos=0;
    std::mt19937 gen(317);
    for (int i=0;i<14000;i++) {
      if (i%137==0) {
        pos=i==0 ? 0 : (gen()%2 ? len-10000 : gen()%(len-7000));
        assert(d.Seek(pos,SEEK_SET)==pos);
      }
      if (i%31==0 && len-pos>=830) {
        pos+=830;
        assert(d.Seek(830,SEEK_CUR)==pos);
      }
      const int n=d.Read(data,1+gen()%sizeof(data));
      assert(n>=0 && (n || pos==len));
      for (int j=0;j<n;j++) assert(data[j]==File::Byte(pos++));
    }
    assert(d.Seek(INT64_MIN,SEEK_CUR)<0 && d.Seek(INT64_MAX,SEEK_END)<0);
    assert(d.Seek(-7,SEEK_END)==len-7);
    for(int i=7;i;i--) assert(d.Read(data,1)==1 && *data==File::Byte(len-i));
    assert(d.Read(data,1)==0);
  }
  File f;
  f.block=1;
  {
    Ring d(f,f.size);
    while(f.block!=2) std::this_thread::sleep_for(1ms);
    assert(d.Seek(4097,SEEK_SET)==4097);
    f.block=3;
    uint8_t b;
    assert(d.Read(&b,1)==1 && b==File::Byte(4097));
  }
  for(int type : {0,1}) {
    File g;g.fail=type;g.truncated=type ? g.size : 0;
    Ring d(g,g.size);
    uint8_t b;
    assert(d.Read(&b,1)==-1);
    g.truncated=g.size;
    assert(d.Seek(1201,SEEK_SET)==1201);
    assert(d.Read(&b,1)==1 && b==File::Byte(1201));
  }
  std::puts("PASS short reads, wraps, seeks including 64-bit, in-flight discard, EOF and errors");
}
