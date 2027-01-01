// SPDX-License-Identifier: GPL-2.0-or-later
// Single-worker XODK local playback.
#include <runtime/kernel/kernel.h>
#include <new>
namespace
{
struct PageFrames
{
  AVBufferPool* cache{};
  int pitch{}, height{};
  size_t chromaStart{}, chromaBytes{};

  static void Install(AVCodecContext* c, const KODI::MEMORY::MemoryStatus& memory)
  {
    const auto budget = KODI::MEMORY::TitleMemoryBudget(memory);
    if (budget != 64 * 1024 * 1024 || !c || c->opaque || c->active_thread_type ||
        !c->codec || !(c->codec->capabilities & AV_CODEC_CAP_DR1) ||
        c->get_buffer2 != avcodec_default_get_buffer2 ||
        (c->codec_id != AV_CODEC_ID_H264 && c->codec_id != AV_CODEC_ID_MPEG4))
      return;
    if (auto* p = new (std::nothrow) PageFrames)
    {
      c->opaque = p;
      c->get_buffer2 = Get;
    }
  }

  static void Close(AVCodecContext*& c)
  {
    auto* p = c && c->get_buffer2 == Get ? static_cast<PageFrames*>(c->opaque) : nullptr;
    avcodec_free_context(&c);
    if (!p)
      return;
    AVBufferPool* cache = p->cache;
    // The final callback may run asynchronously, or delete p inside uninit.
    if (cache)
      av_buffer_pool_uninit(&cache);
    else
      Done(p);
  }

  static void Done(void* opaque)
  {
    delete static_cast<PageFrames*>(opaque);
  }

  static void Release(void*, uint8_t* pixels)
  {
    void* base = pixels;
    SIZE_T amount = 0;
    if (!NT_SUCCESS(NtFreeVirtualMemory(&base, &amount, MEM_RELEASE)))
      CLog::Log(LOGERROR, "Xbox video picture release failed");
  }

  static AVBufferRef* Allocate(void* opaque, size_t bytes)
  {
    void* base = nullptr;
    SIZE_T amount = bytes;
    // Virtual addresses are contiguous. GL continues to use separate textures.
    if (!NT_SUCCESS(NtAllocateVirtualMemory(&base, 0, &amount, MEM_RESERVE | MEM_COMMIT,
                                           PAGE_READWRITE)))
      return nullptr;
    auto* pixels = static_cast<uint8_t*>(base);
    auto* b = av_buffer_create(pixels, bytes, Release, opaque, 0);
    if (!b)
      Release(opaque, pixels);
    return b;
  }

  static int Get(AVCodecContext* c, AVFrame* f, int flags)
  {
    auto& p = *static_cast<PageFrames*>(c->opaque);
    int w = f->width, h = f->height;
    if (f->format != AV_PIX_FMT_YUV420P || w < 1 || h < 1 || w > 1280 || h > 736 ||
        c->hw_frames_ctx)
      return avcodec_default_get_buffer2(c, f, flags);
    int align[AV_NUM_DATA_POINTERS]{};
    avcodec_align_dimensions2(c, &w, &h, align);
    if (w < f->width || h < f->height || w > 1344 || h > 768)
      return AVERROR(EINVAL);
    // Preserve the decoder's Y:U:V pitch ratio and allow a full line of SIMD
    // overread padding at each plane boundary. Match libavcodec's alignment.
    const int yPitch = (w + 63) & ~63;
    const int cPitch = yPitch / 2;
    if (align[0] <= 0 || align[1] <= 0 || align[2] <= 0 || yPitch % align[0] ||
        cPitch % align[1] || cPitch % align[2] ||
        (p.cache && (p.pitch != yPitch || p.height != h)))
      return avcodec_default_get_buffer2(c, f, flags);
    if (!p.cache)
    {
      p.pitch = yPitch;
      p.height = h;
      p.chromaStart = size_t(yPitch) * h + 64;
      p.chromaBytes = (size_t(cPitch) * ((h + 1) / 2) + 127) & ~size_t(63);
      const size_t bytes = p.chromaStart + 2 * p.chromaBytes;
      p.cache = av_buffer_pool_init2(bytes, &p, Allocate, Done);
      if (!p.cache)
        return AVERROR(ENOMEM);
    }
    f->buf[0] = av_buffer_pool_get(p.cache);
    if (!f->buf[0])
      return AVERROR(ENOMEM);
    f->extended_data = f->data;
    f->linesize[0] = yPitch;
    f->linesize[1] = f->linesize[2] = cPitch;
    f->data[0] = f->buf[0]->data;
    f->data[1] = f->data[0] + p.chromaStart;
    f->data[2] = f->data[1] + p.chromaBytes;
    return 0;
  }
};
}
