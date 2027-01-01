// SPDX-License-Identifier: GPL-2.0-or-later
// Execute the exact packet and page callbacks with a host libavcodec. The kernel
// adapter checks allocation lifetime only. No host timing implies Xbox speed.
#include <algorithm>
#include <cassert>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <string>
#include <map>
#include <new>
#include <cstdint>
extern "C" {
#include <libavformat/avformat.h>
#include <libavcodec/avcodec.h>
#include <libavutil/adler32.h>
}

#ifdef NDEBUG
#error This regression requires assertions.
#endif
using SIZE_T = size_t;
static constexpr int MEM_RELEASE = 1, MEM_RESERVE = 2, MEM_COMMIT = 4, PAGE_READWRITE = 8;
static bool NT_SUCCESS(int s) { return s==0; }
static bool deny{};
static unsigned done{}, allocations{}, releases{};
static std::map<void*, size_t> live;
static int NtAllocateVirtualMemory(void** out, int bits, size_t* size, int flags, int prot)
{
  assert(!*out && !bits && flags==(MEM_RESERVE|MEM_COMMIT) && prot==PAGE_READWRITE);
  if (deny)
    return -1;
  // Reserve a guard after each allocation. Verify it on release.
  const size_t rounded=(*size+4095)&~size_t(4095);
  void* p=::operator new(rounded+4096,std::align_val_t(4096));
  std::memset(p,0,rounded);
  std::memset(static_cast<unsigned char*>(p)+rounded,0xa3,4096);
  assert(live.emplace(p,rounded).second);
  ++allocations;
  *out=p;
  *size=rounded;
  return 0;
}
static int NtFreeVirtualMemory(void** out, size_t* count, int flags)
{
  assert(*out && !*count && flags==MEM_RELEASE && live.count(*out)==1);
  auto* guard=static_cast<unsigned char*>(*out)+live.at(*out);
  for (int i=0;i!=4096;++i)
    assert(guard[i]==0xa3);
  live.erase(*out);
  ::operator delete(*out,std::align_val_t(4096));
  ++releases;
  return 0;
}
static void life(const char* event,const void*,long a=0,long b=0)
{
  if (!std::strcmp(event,"pool.new.release"))
  {
    assert(a==b);
    ++done;
  }
}
namespace KODI::MEMORY {
struct MemoryStatus { uint64_t budget; };
uint64_t TitleMemoryBudget(const MemoryStatus& m){return m.budget;}
}
#ifdef TEST_LEAD2
#include "PacketLead2.inc"
#else
#include "PacketLead.inc"
#endif
#include "PageFrames.inc"

static void queueChecks()
{
  PacketLead queue;
  assert(queue.Start());
  AVPacket* pkt=av_packet_alloc();
  assert(pkt);
  for (unsigned round=0; round<200; ++round)
  {
    unsigned count=0;
    while (!queue.Full())
    {
      assert(queue.Next(2,0,9000)==PacketLead::Demux);
      int bytes=round%3==0 ? 0 : round%3==1 ? 18000 : 270000;
      assert(av_new_packet(pkt,bytes)==0);
      pkt->pts=count++;
      assert(queue.Push(pkt) && !pkt->buf);
    }
    assert(queue.Next(2,0,9000)==PacketLead::Wait);
#ifdef TEST_LEAD2
    assert(count==(round%3==2?2u:16u));
#else
    assert(count==(round%3==0?16u:round%3==1?11u:1u));
#endif
    assert(!queue.Push(pkt));
    if (round%7==0) { queue.Clear(); continue; }
    queue.atEnd=true;
    for (unsigned i=0;i<count;++i)
    {
      assert(queue.Next(0,15000,9000)==PacketLead::Decode);
      queue.Pop(pkt);
      assert(pkt->pts==i);
      av_packet_unref(pkt);
    }
    assert(queue.Empty() && queue.Next(1,1000,9000)==PacketLead::Wait);
    assert(queue.Next(0,0,9000)==PacketLead::Drain);
    queue.atEnd=false;
  }
  av_packet_free(&pkt);
}

static void run(const char* path, uint32_t expected)
{
  AVFormatContext* input=nullptr;
  assert(avformat_open_input(&input,path,nullptr,nullptr)==0);
  const int stream=av_find_best_stream(input,AVMEDIA_TYPE_VIDEO,-1,-1,nullptr,0);
  assert(stream>=0);
  AVCodecParameters* params=input->streams[stream]->codecpar;
  auto* dec=avcodec_find_decoder(params->codec_id);
  assert(dec);
  AVCodecContext* c=avcodec_alloc_context3(dec);
  assert(c && !avcodec_parameters_to_context(c,params));
  c->thread_count=1;
  assert(!avcodec_open2(c,dec,nullptr));
  PageFrames::Install(c,{128*1024*1024});
  assert(c->get_buffer2==avcodec_default_get_buffer2 && !c->opaque);
  PageFrames::Install(c,{64*1024*1024});
  assert(c->get_buffer2==PageFrames::Get && c->opaque);
  AVPacket* pkt=av_packet_alloc();
  AVFrame* f=av_frame_alloc();
  AVFrame* held=nullptr;
  assert(pkt && f);
  // Fail the initial page request. Reuse the same owner on the next request.
  deny=true;
  const auto oldFormat=c->pix_fmt;
  c->pix_fmt=AV_PIX_FMT_YUV420P;
  f->format=AV_PIX_FMT_YUV420P;
  f->width=(c->width+15)&~15;
  f->height=(c->height+15)&~15;
  assert(f->width>0 && f->height>0);
  assert(c->get_buffer2(c,f,0)==AVERROR(ENOMEM) && !f->buf[0] && live.empty());
  av_frame_unref(f);
  c->pix_fmt=oldFormat;
  deny=false;
  PacketLead queue;
  assert(queue.Start());
  int frames=0;
  AVAdler hash=1;
  auto first=allocations;
  for (;;)
  {
    // Artificially fill the queue to also cover wraparound and burst reads.
    auto step=queue.Next(queue.Blocked()?0:2,0,9000);
    if (step==PacketLead::Demux)
    {
      const int rc=av_read_frame(input,pkt);
      if (rc==AVERROR_EOF)
        queue.atEnd=true;
      else
      {
        assert(rc>=0);
        if (pkt->stream_index==stream)
          assert(queue.Push(pkt));
        av_packet_unref(pkt);
      }
      continue;
    }
    assert(step==PacketLead::Decode || step==PacketLead::Drain);
    if (step==PacketLead::Decode)
      queue.Pop(pkt);
    assert(!avcodec_send_packet(c, step==PacketLead::Drain ? nullptr : pkt));
    av_packet_unref(pkt);
    int rc;
    while ((rc=avcodec_receive_frame(c,f))>=0)
    {
      if (!f->buf[0] || f->buf[1])
      {
        auto* inspect=static_cast<PageFrames*>(c->opaque);
        std::fprintf(stderr,"Unexpected plane layout w=%d h=%d coded %dx%d pitch=%d height=%d gets=%u other=%u\n",
                     f->width,f->height,c->coded_width,c->coded_height,inspect->pitch,inspect->height,inspect->gets,inspect->other);
      }
      assert(f->format==AV_PIX_FMT_YUV420P && f->buf[0] && !f->buf[1]);
      for (int i=0;i<3;++i)
      {
        const auto rows=i ? (f->height+1)/2 : f->height;
        const auto width=i ? (f->width+1)/2 : f->width;
        for (int y=0;y<rows;++y)
          hash=av_adler32_update(hash,f->data[i]+f->linesize[i]*y,width);
      }
      ++frames;
      av_frame_free(&held);
      held=av_frame_clone(f);
      assert(held);
      av_frame_unref(f);
    }
    assert(rc==AVERROR(EAGAIN) || rc==AVERROR_EOF);
    if (step==PacketLead::Drain) break;
  }
  assert(frames>0 && held && hash==expected);
  auto* p=static_cast<PageFrames*>(c->opaque);
  assert(!p->other && p->errors==1);
  auto before=done;
  PageFrames::Close(c);
  assert(!c && live.size()==1 && done==before);
  av_frame_free(&held);
  assert(live.empty() && done==before+1 && allocations==releases);
  av_frame_free(&f);
  av_packet_free(&pkt);
  avformat_close_input(&input);
  std::printf("pass %d frames Adler32=%08x buffers=%u\n",frames,unsigned(hash),allocations-first);
}
int main(int argc,char** argv)
{
  assert(argc>=3 && (argc-1)%2==0);
  queueChecks();
  for (int i=1;i<argc;i+=2)
    run(argv[i],static_cast<uint32_t>(std::strtoul(argv[i+1],nullptr,16)));
}
