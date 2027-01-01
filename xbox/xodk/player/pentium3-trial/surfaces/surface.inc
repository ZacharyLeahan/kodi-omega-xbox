// SPDX-License-Identifier: GPL-2.0-or-later
// Experimental XODK decoder surfaces, based on Omega's yt-gpu and film-lab prototypes.
// Single decoder owner, one renderer. No dependency on FFmpeg's optional pool locks.
#include <xodk/runtime/memory.hpp>
#include <xodk/graphics/gpu.hpp>
#include <new>
#include <cstring>

struct XboxSurfaceLayout
{
  int pitch[3]{}, rows[3]{};
  size_t offset[3]{}, bytes{};
  bool Init(AVCodecContext* c, const AVFrame* f)
  {
    if (f->format != AV_PIX_FMT_YUV420P || c->pix_fmt != f->format ||
        f->width < 1 || f->width > 1280 || f->height < 1 || f->height > 736)
      return false;
    int w=f->width, h=f->height, required[AV_NUM_DATA_POINTERS]{};
    avcodec_align_dimensions2(c,&w,&h,required);
    if (w < f->width || h < f->height || w > 1280 || h > 800)
      return false;
    // Both chroma and luma pitches have to be multiples of 64 for NV2A.
    // Use an odd number of 64-byte chroma lines to avoid power-of-two cache aliasing.
    int chroma = (((w+1)/2 + 63) / 64 | 1) * 64;
    for (int i=0; i<3; ++i)
    {
      pitch[i]=i ? chroma : 2*chroma;
      rows[i]=i ? (h+1)/2 : h;
      if (required[i] && pitch[i] % required[i]) return false;
      // A guard row on each side in addition to FFmpeg's aligned dimensions.
      offset[i]=(bytes+pitch[i]+127)&~size_t(127);
      bytes=offset[i]+size_t(rows[i]+1)*pitch[i];
    }
    return true;
  }
};

struct XboxDmaSlot
{
  // One bank ref and one per live AVBuffer (including all CPU and GPU AVBufferRefs).
  std::atomic<unsigned> refs{1};
  uint8_t* raw{};
  size_t bytes{};
  void Release()
  {
    if (refs.fetch_sub(1, std::memory_order_acq_rel)==1)
    {
      xodk::runtime::memory::FreeContiguous(raw);
      delete this;
    }
  }
  static void Retire(void* user, uint8_t*)
  {
    static_cast<XboxDmaSlot*>(user)->Release();
  }
  AVBufferRef* TryAcquire()
  {
    unsigned idle=1;
    if (!refs.compare_exchange_strong(idle,2,std::memory_order_acq_rel))
      return nullptr;
    auto* b=av_buffer_create(raw,bytes,Retire,this,0);
    if (!b) Release();
    return b;
  }
};

struct XboxSurfaceBank
{
  static constexpr unsigned MaxSlots=24;
  static constexpr size_t DmaBudget=20*1024*1024;
  XboxDmaSlot* slots[MaxSlots]{};
  std::atomic<unsigned> count{0};
  size_t committed{};
  bool exhausted{};
  ~XboxSurfaceBank()
  {
    for (unsigned i=0; i<count.load(); ++i) slots[i]->Release();
  }
  AVBufferRef* Acquire(size_t bytes)
  {
    using namespace xodk::runtime::memory;
    const unsigned n=count.load(std::memory_order_relaxed);
    for (unsigned i=0; i<n; ++i)
      if (slots[i]->bytes==bytes)
        if (auto* b=slots[i]->TryAcquire()) return b;
    const size_t allocation=(bytes+4095)&~size_t(4095);
    if (exhausted || n>=MaxSlots || committed+allocation>DmaBudget ||
        GetAvailableMemoryBytes()<allocation+12*1024*1024)
      return nullptr;
    auto* slot=new (std::nothrow) XboxDmaSlot;
    if (!slot) return nullptr;
    slot->raw=static_cast<uint8_t*>(AllocateContiguous(allocation,CacheMode::CACHED,
                                                       4096,GPU_ADDRESS_LIMIT));
    if (!slot->raw)
    {
      delete slot;
      exhausted=true;
      return nullptr;
    }
    slot->bytes=bytes;
    std::memset(slot->raw,0,bytes);
    committed+=allocation;
    slots[n]=slot;
    count.store(n+1,std::memory_order_release);
    return slot->TryAcquire();
  }
  // Called only with a live frame reference under the player's frame lock.
  XboxDmaSlot* Match(const AVFrame* f) const
  {
    if (f->format!=AV_PIX_FMT_YUV420P || !f->buf[0] ||
        f->width<1 || f->width>1280 || f->height<1 || f->height>720)
      return nullptr;
    auto* opaque=av_buffer_get_opaque(f->buf[0]);
    const unsigned n=count.load(std::memory_order_acquire);
    for (unsigned i=0; i<n; ++i)
    {
      auto* slot=slots[i];
      if (opaque!=slot || f->buf[0]->data!=slot->raw || f->buf[0]->size!=slot->bytes)
        continue;
      // Avoid subtracting unrelated pointers. Permit aligned crops only if the
      // actual last DMA row is inside this allocation.
      const uintptr_t base=reinterpret_cast<uintptr_t>(slot->raw);
      uintptr_t end=base;
      for (int p=0; p<3; ++p)
      {
        const uintptr_t addr=reinterpret_cast<uintptr_t>(f->data[p]);
        const int pitch=f->linesize[p];
        const int w=p ? (f->width+1)/2 : f->width;
        const int h=p ? (f->height+1)/2 : f->height;
        if (addr<end || (addr&127) || addr-base>slot->bytes || pitch<w || pitch>2048 ||
            (pitch&63) || size_t(pitch)*h>slot->bytes-(addr-base))
          return nullptr;
        end=addr+size_t(pitch)*h;
      }
      return slot;
    }
    return nullptr;
  }
};

static int XboxGetSurface(AVCodecContext* c, AVFrame* f, int flags)
{
  XboxSurfaceLayout layout;
  if (!layout.Init(c,f)) return avcodec_default_get_buffer2(c,f,flags);
  auto* bank=static_cast<XboxSurfaceBank*>(c->opaque);
  auto* b=bank->Acquire(layout.bytes);
  // Low contiguous RAM can run out well before ordinary RAM. Do not switch
  // reference strides if that happens. This fallback never reaches the binder.
  if (!b) b=av_buffer_allocz(layout.bytes+127);
  if (!b) return AVERROR(ENOMEM);
  const size_t padding=(-reinterpret_cast<uintptr_t>(b->data))&127;
  f->buf[0]=b;
  for (int p=0; p<3; ++p)
  {
    f->data[p]=b->data+padding+layout.offset[p];
    f->linesize[p]=layout.pitch[p];
  }
  f->extended_data=f->data;
  return 0;
}
