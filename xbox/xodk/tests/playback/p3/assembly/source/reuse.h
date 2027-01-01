// SPDX-License-Identifier: LGPL-2.1-or-later
// Scratch experiment for FFmpeg single-worker H.264. Never stores a reference
// to the prediction destination. Cache the completed, unweighted luma prediction.
#include <stdint.h>
#include "libavcodec/h264qpel.h"
#ifndef P3_BITS
#define P3_BITS 7
#endif
#define P3_SLOTS (1u<<P3_BITS)
#ifndef P3_PHASES
// 2,0 0,2 2,2 and the four mixed phases adjacent to 2,2.
#define P3_PHASES 0x4f44u
#endif
static unsigned p3_epoch;
unsigned p3_reuse_hits,p3_reuse_misses,p3_reuse_writes;
unsigned p3_reuse_lookups,p3_reuse_evictions,p3_reuse_bytes;
unsigned p3_reuse_phase_hits[16],p3_reuse_phase_lookups[16];
struct p3_key { uintptr_t source; int pitch; unsigned epoch, type; };
static struct p3_key p3_keys[P3_SLOTS] __attribute__((aligned(64)));
static uint8_t p3_pixels[P3_SLOTS][256] __attribute__((aligned(64)));
void p3_reuse_begin(void){
    if (++p3_epoch==0){
        for(unsigned i=0;i<P3_SLOTS;i++)p3_keys[i].epoch=0;
        p3_epoch=1;
    }
}
void p3_reuse_end(void){
    // Keep the next generation unique by retiring all prior tags before disabling.
    for(unsigned i=0;i<P3_SLOTS;i++)p3_keys[i].epoch=0;
    p3_epoch=0;
}
void p3_reuse_reset(void){
    p3_reuse_end();
    p3_reuse_hits=p3_reuse_misses=p3_reuse_writes=0;
    p3_reuse_lookups=p3_reuse_evictions=p3_reuse_bytes=0;
    for(int i=0;i<16;i++)p3_reuse_phase_hits[i]=p3_reuse_phase_lookups[i]=0;
}
#ifdef P3_STATS
#define P3_BUMP(field) (++p3_reuse_##field)
#else
#define P3_BUMP(field) ((void)0)
#endif
// All MMX copy and blend operations leave x87 ready for FFmpeg. Both pitches
// are signed. Every source access stays inside the n by n region.
#define P3_COPY(hi,blendlo,blendhi,storehi) \
    __asm__ volatile( \
      "1:\n\tmovq (%[s]), %%mm0\n\t" hi blendlo blendhi \
      "movq %%mm0,(%[d])\n\t" storehi \
      "addl %[ds],%[d]\n\taddl %[ss],%[s]\n\tdecl %[h]\n\tjnz 1b\n\temms" \
      : [s]"+&r"(src),[d]"+&r"(dst),[h]"+&r"(n) \
      : [ds]"r"(ds),[ss]"r"(ss) \
      : "mm0","mm1","memory","cc")
static inline __attribute__((always_inline)) void
p3_blit(uint8_t *dst,int ds,const uint8_t *src,int ss,int n,int avg){
    if(n==16){
        if(avg)P3_COPY("movq 8(%[s]),%%mm1\n\t","pavgb (%[d]),%%mm0\n\t",
                      "pavgb 8(%[d]),%%mm1\n\t","movq %%mm1,8(%[d])\n\t");
        else P3_COPY("movq 8(%[s]),%%mm1\n\t","","","movq %%mm1,8(%[d])\n\t");
    }else{
        if(avg)P3_COPY("","pavgb (%[d]),%%mm0\n\t","","");
        else P3_COPY("","","","");
    }
}
#undef P3_COPY
static inline __attribute__((always_inline)) int
p3_eligible(int emu,int pixel_shift,int chroma,int complex,int threaded,int height,int phase){
    return !emu && !pixel_shift && chroma==1 && !complex && !threaded &&
           (height==8 || height==16) && ((P3_PHASES>>phase)&1u) && p3_epoch;
}
static __attribute__((noinline)) void
p3_cached(qpel_mc_func fun,uint8_t *dst,const uint8_t *src,int pitch,
          int width,int phase,int avg){
    const uintptr_t addr=(uintptr_t)src;
    const unsigned typ=(unsigned)phase+((unsigned)width<<4);
    unsigned hash=((addr>>4)^(addr>>12)^(addr>>20)^typ)&(P3_SLOTS-1);
    struct p3_key *k=p3_keys+hash;
#ifdef P3_STATS
    ++p3_reuse_lookups;
    ++p3_reuse_phase_lookups[phase];
#endif
    if(k->epoch==p3_epoch && k->source==addr && k->pitch==pitch && k->type==typ){
        P3_BUMP(hits);
#ifdef P3_STATS
        p3_reuse_bytes+=width*width;
        ++p3_reuse_phase_hits[phase];
#endif
        p3_blit(dst,pitch,p3_pixels[hash],width,width,avg);
        return;
    }
    P3_BUMP(misses);
    fun(dst,src,pitch);
    if(avg)return; // Never store the destination-dependent blend.
    P3_BUMP(writes);
#ifdef P3_STATS
    p3_reuse_evictions+=k->epoch==p3_epoch;
#endif
    p3_blit(p3_pixels[hash],width,dst,pitch,width,0);
    *k=(struct p3_key){addr,pitch,p3_epoch,typ};
}
