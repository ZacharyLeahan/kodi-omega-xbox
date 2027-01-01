// SPDX-License-Identifier: GPL-2.0-or-later
#include <cstdlib>
#include <cstdio>
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <cassert>
using GLsizei=int;
struct {int x,y,height,width;} region;
struct {size_t pitch;} storage;
struct {const uint8_t *texels; size_t rowBytes;} view;
void test(uint8_t* level) {
unsigned texelBytes=1;
#include "store.inc"
abort();
}
alignas(64) uint8_t src[2000000],dst[2000000],ref[2000000];
int main() {
  for(auto& b:src)b=rand();
  int count=0;
  for (int w:{640,1280}) for (int h:{128,360,720}) for(int y:{0,2}) for(int pad:{0,32,64,128}) for(int ofs:{0,16,32,48}){
    region={0,y,h,w};storage={size_t(w)};view={src+ofs,size_t(w+pad)};
    memset(dst,27,sizeof(dst));memset(ref,27,sizeof(ref));
    for(int i=0;i<h;i++) memcpy(ref+(y+i)*w,view.texels+i*view.rowBytes,w);
    test(dst);assert(!memcmp(dst,ref,sizeof(dst))); count++;
  }
  printf("copy + guards %d OK\n",count);
}
