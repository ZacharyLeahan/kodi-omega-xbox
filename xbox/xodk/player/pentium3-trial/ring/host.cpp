// SPDX-License-Identifier: GPL-2.0-or-later
// Host test uses real n9.1 libavutil/buffer.c, with host memory, no GPU and
// simulated 420p dimension alignment for H.264 and MPEG-4.
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cassert>
#include <cstring>
#include <atomic>
#include <thread>
#include <array>
#include <vector>
#ifdef _WIN32
#include <malloc.h>
#else
static void* _aligned_malloc(size_t bytes, size_t align) {return std::aligned_alloc(align,bytes);}
static void _aligned_free(void* p) {std::free(p);}
#endif
extern "C" {
#include "libavcodec/avcodec.h"
void* av_malloc(size_t n){return malloc(n);}
void* av_mallocz(size_t n){return calloc(1,n);}
void av_free(void* p){free(p);}
void av_freep(void* addr){void* p; memcpy(&p,addr,sizeof(p)); free(p); p=nullptr; memcpy(addr,&p,sizeof(p));}
void* av_realloc(void* p, size_t n){return realloc(p,n);}
void av_log(void*, int, const char*, ...){}
void avcodec_align_dimensions2(AVCodecContext* c,int* w,int* h,int* a){
  *w=(*w+15)&~15;
  *h=((*h+31)&~31)+(c->codec_id==AV_CODEC_ID_H264?2:0);
  for(int i=0;i<4;++i) a[i]=32;
}
int avcodec_default_get_buffer2(AVCodecContext*,AVFrame*,int){return -9;}
}
static std::atomic<int> slotsLive{};
static bool fail{};
namespace xodk::runtime::memory {
enum class CacheMode{CACHED};
constexpr uintptr_t GPU_ADDRESS_LIMIT=0x03FFAFFF;
void FreeContiguous(void* ptr){if(ptr){--slotsLive;_aligned_free(ptr);}}
void* AllocateContiguous(size_t bytes, CacheMode, size_t align,uintptr_t highest){
  assert(align==4096 && highest==GPU_ADDRESS_LIMIT);
  if(fail) return nullptr;
  void* ptr=_aligned_malloc(bytes,align);
  assert(ptr);++slotsLive;return ptr;
}
size_t GetAvailableMemoryBytes(){return 80*1024*1024;}
}
#include "surface.inc"

struct CXboxPlanarVideo {bool Allocated() const {return false;}};
#include "ring.inc"

int main()
{
  AVCodecContext ctx{};
  ctx.pix_fmt=AV_PIX_FMT_YUV420P;
  AVFrame frame{};
  frame.format=AV_PIX_FMT_YUV420P;
  unsigned tested=0;
  for(auto codec : {AV_CODEC_ID_H264, AV_CODEC_ID_MPEG4})
  {
    ctx.codec_id=codec;
    for(int w=1;w<=1280;++w)
    for(int h=1;h<=736;++h)
    {
      frame.width=w;frame.height=h;
      XboxSurfaceLayout l;
      assert(l.Init(&ctx,&frame));
      assert(l.pitch[0]==2*l.pitch[1] && l.pitch[1]==l.pitch[2]);
      size_t end=0;
      for(int i=0;i<3;++i){
        assert(l.pitch[i]>=(i ? (w+1)/2 : w) && l.pitch[i]%64==0);
        assert(l.rows[i]>=(i ? (h+1)/2 : h));
        assert(!(l.offset[i]%128) && l.offset[i]>=end+l.pitch[i]);
        end=l.offset[i]+size_t(l.rows[i]+1)*l.pitch[i];
      }
      assert(end==l.bytes);
      ++tested;
    }
  }
  ctx.codec_id=AV_CODEC_ID_H264;
  frame.width=1280;frame.height=720;
  auto* bank=new XboxSurfaceBank;
  ctx.opaque=bank;
  assert(!XboxGetSurface(&ctx,&frame,0));
  auto* first=bank->Match(&frame);
  assert(first && first->refs.load()==2);
  assert(frame.linesize[0]==1408 && frame.linesize[1]==704 && frame.linesize[2]==704);
  frame.data[1]+=64; assert(!bank->Match(&frame)); frame.data[1]-=64;
  frame.linesize[1]*=-1;assert(!bank->Match(&frame));frame.linesize[1]*=-1;
  auto* saved=av_buffer_ref(frame.buf[0]);
  av_buffer_unref(&frame.buf[0]);
  assert(first->refs.load()==2);
  assert(!XboxGetSurface(&ctx,&frame,0) && bank->Match(&frame)!=first);
  av_buffer_unref(&frame.buf[0]);
  // Simulate an outstanding fence after the last AVBuffer has gone away.
  auto* sampled=av_buffer_ref(saved);
  assert(sampled && !av_buffer_is_writable(saved));
  av_buffer_unref(&saved);
  assert(first->refs.load()==2);
  assert(!XboxGetSurface(&ctx,&frame,0) && bank->Match(&frame)!=first);
  av_buffer_unref(&frame.buf[0]);
  av_buffer_unref(&sampled);
  assert(!XboxGetSurface(&ctx,&frame,0) && bank->Match(&frame)==first);
  av_buffer_unref(&frame.buf[0]);

  // Rotate three held references. Never a zero or unpassed fence.
  XboxVideoRing ring;
  auto pick=[&](unsigned ready){return ring.Pick([&](uint32_t f){return f<=ready;});};
  assert(!ring.Allocated());
  for(int i=0;i<3;++i)
  {
    int k=pick(0);
    assert(k==i);
    assert(!XboxGetSurface(&ctx,&frame,0));
    auto& view=ring.sets[k];
    view.held=av_buffer_ref(frame.buf[0]);
    assert(view.held && !av_buffer_is_writable(frame.buf[0]));
    av_buffer_unref(&frame.buf[0]);
    view.fence=10+i;
    ring.current=k;
  }
  assert(ring.Allocated() && pick(9)==-1 && pick(10)==0);
  ring.sets[0].fence=0;
  assert(pick(10)==-1 && pick(11)==1);
  ring.sets[0].fence=13;
  for (int i=0;i<20000;++i)
  {
    const unsigned allowed=11+i;
    int k=pick(allowed);
    assert(k>=0 && ring.sets[k].fence==allowed);
    auto& view=ring.sets[k];
    assert(!XboxGetSurface(&ctx,&frame,0));
    for (auto& v:ring.sets) assert(v.held->data!=frame.buf[0]->data);
    auto* hold=av_buffer_ref(frame.buf[0]);
    av_buffer_unref(&frame.buf[0]);
    av_buffer_unref(&view.held);
    view.held=hold;
    view.fence=allowed+3;
    ring.current=k;
    assert(pick(allowed)==-1);
  }
  for(auto& view:ring.sets) av_buffer_unref(&view.held);
  assert(!ring.Allocated());
  puts("PASS three independent fences, zero fence, busy fallback, 20000 rotations");

  // Exhaust the low-RAM budget, check the same stride on CPU fallback.
  std::vector<AVBufferRef*> held;
  for(unsigned i=0;i<16;++i){
    assert(!XboxGetSurface(&ctx,&frame,0));
    assert(frame.linesize[0]==1408 && frame.linesize[1]==704);
    assert((frame.buf[0]->size>0) && frame.data[2]+360*704<=frame.buf[0]->data+frame.buf[0]->size);
    assert((i<13)==(bank->Match(&frame)!=nullptr));
    held.push_back(frame.buf[0]);
    frame.buf[0]=nullptr;
  }
  for(auto* b : held) av_buffer_unref(&b);

  std::atomic<AVBufferRef*> mailbox{};
  constexpr int stress=50000;
  std::thread render([&]{
    for(int i=0;i<stress;++i){
      AVBufferRef* b;
      while(!(b=mailbox.exchange(nullptr)))std::this_thread::yield();
      auto* slot=static_cast<XboxDmaSlot*>(av_buffer_get_opaque(b));
      assert(slot && slot->refs.load()==2);
      auto* dma=av_buffer_ref(b);
      assert(dma && !av_buffer_is_writable(b));
      av_buffer_unref(&b);
      assert(slot->refs.load()==2);
      assert(slot->raw[0]==uint8_t(i));
      av_buffer_unref(&dma);
    }
  });
  for(int i=0;i<stress;++i){
    assert(!XboxGetSurface(&ctx,&frame,0));
    frame.buf[0]->data[0]=uint8_t(i);
    while(mailbox.load())std::this_thread::yield();
    mailbox.store(frame.buf[0]);
    frame.buf[0]=nullptr;
  }
  render.join();
  assert(!XboxGetSurface(&ctx,&frame,0));
  auto* gpu=av_buffer_ref(frame.buf[0]);
  assert(gpu && !av_buffer_is_writable(frame.buf[0]));
  delete bank;
  assert(slotsLive==1);
  av_buffer_unref(&frame.buf[0]);
  assert(slotsLive==1);
  av_buffer_unref(&gpu);
  assert(slotsLive==0);
  XboxSurfaceBank noDma;
  fail=true;
  ctx.opaque=&noDma;
  assert(!XboxGetSurface(&ctx,&frame,0));
  assert(!noDma.Match(&frame) && frame.linesize[0]==1408 && frame.linesize[1]==704);
  av_buffer_unref(&frame.buf[0]);
  frame.format=AV_PIX_FMT_YUV444P;
  assert(XboxGetSurface(&ctx,&frame,0)==-9);
  printf("PASS %u layouts, %d AVBuffer handoffs, busy slots, clone lifetime, teardown, budget and allocation failures\n",tested,stress);
}
