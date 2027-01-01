// SPDX-License-Identifier: LGPL-2.1-or-later
#include "libavcodec/h264dec.h"
#include "reuse.h"
#include "part.h"
void no_qpel(H264QpelContext* c,int b){}
void no_chroma(H264ChromaContext* c,int b){}
void *memset(void *d,int x,size_t n){volatile uint8_t *o=d;while(n--)*o++=x;return d;}
void *memcpy(void *d,const void *s,size_t n){volatile uint8_t *o=d;const uint8_t*i=s;while(n--)*o++=*i++;return d;}
#define CAP (80*1408)
static uint8_t pix[CAP] __attribute__((aligned(64)));
static uint8_t got[CAP] __attribute__((aligned(64)));
static uint8_t ref[CAP] __attribute__((aligned(64)));
static uint8_t tmp[CAP] __attribute__((aligned(64)));
static uint8_t dummy[CAP] __attribute__((aligned(64)));
static H264Context h;
static H264SliceContext sl;
static H264Ref pic;
static AVCodecContext ctx;
static H264QpelContext plain;
static unsigned seed=5326,edges;
static uint8_t rnd(void){seed=1664525u*seed+1013904223u;return seed>>24;}
static int x87(void){
    int val;
    __asm__ volatile("fld1; fld1; faddp; fistpl %0":"=m"(val)::"memory");
    return val==2;
}
static void edge(uint8_t *d,const uint8_t *s,ptrdiff_t ds,ptrdiff_t ss,
                 int w,int ht,int x,int y,int width,int height){
    edges++;
    for(int j=0;j<ht;j++)for(int i=0;i<w;i++)d[i+j*ds]=s[i+j*ss];
}
static void chroma(uint8_t *d,const uint8_t *s,ptrdiff_t p,int n,int x,int y){}
static int one(int width,int phase,int avg,int pitch,int pad,int mode,int rect){
    int q=width==16?0:width==8?1:2;
    int delta=rect==1?width:rect==2?pitch*width:0;
    int emu=mode==1;
    int b=36*1408+pad;
    pic.data[0]=pix+b;
    pic.data[1]=pic.data[2]=dummy+b;
    h.avctx=&ctx;h.mb_width=64;h.mb_height=48;
    ctx.active_thread_type=mode==2;
    h.vdsp.emulated_edge_mc=edge;
    sl.is_complex=mode==3;
    sl.edge_emu_buffer=tmp+36*1408;
    sl.mb_linesize=pitch;sl.mb_uvlinesize=pitch/2;
    sl.mv_cache[0][scan8[0]][0]=(emu?0:24)+(phase&3);
    sl.mv_cache[0][scan8[0]][1]=(emu?0:24)+(phase>>2);
    uint8_t *o=got+b,*r=ref+b;
    const uint8_t *s=pix+b+(emu?0:6+6*pitch);
    for(int j=0;j<18;j++)for(int i=-8;i<24;i++)o[j*pitch+i]=r[j*pitch+i]=rnd();
    const qpel_mc_func *op=(avg?h.h264qpel.avg_h264_qpel_pixels_tab:h.h264qpel.put_h264_qpel_pixels_tab)[q];
    qpel_mc_func ff=(avg?plain.avg_h264_qpel_pixels_tab:plain.put_h264_qpel_pixels_tab)[q][phase];
    unsigned prior=p3_reuse_lookups,old_edges=edges;
    mc_dir_part(&h,&sl,&pic,0,!rect,rect==2?2*width:width,delta,0,o,dummy+b,dummy+b,0,0,op,chroma,0,1);
    if(!x87())return 3;
    ff(r,s,pitch);
    if(rect)ff(r+delta,s+delta,pitch);
    if((mode||width==4)&&p3_reuse_lookups!=prior)return 4;
    if(emu && edges==old_edges)return 5;
    for(int j=0;j<18;j++)for(int i=-8;i<24;i++)if(o[j*pitch+i]!=r[j*pitch+i])return 6;
    return 0;
}
int check(void){
    ff_h264qpel_init_x86(&h.h264qpel,8);
    ff_h264qpel_init(&plain,8);
    p3_reuse_reset();
    if(p3_eligible(0,0,1,0,0,16,10))return 100;
    for(int i=0;i<CAP;i++)pix[i]=rnd();
    for(int t=0;t<64;t++){
        int pitch=(t&2)?1280:1344;if(t&1)pitch=-pitch;
        p3_reuse_begin();
        for(int i=0;i<32;i++)pix[36*1408+i+6*pitch]=rnd();
        for(int k=0;k<6;k++)for(int ph=0;ph<16;ph++)for(int pass=0;pass<4;pass++){
            int rc=one(k==0?16:k>=4?4:8,ph,pass==1||pass==3,pitch,t&31,0,k==2?1:k==3||k==5?2:0);
            if(rc)return 100000+t*1000+k*100+ph*6+rc;
        }
        for(int mode=1;mode<4;mode++)for(int rep=0;rep<8;rep++){
            pix[36*1408]=rnd();
            int rc=one(16,10,rep&1,pitch,0,mode,0);
            if(rc)return 200000+mode*100+rc;
        }
    }
    if(!p3_reuse_evictions||!p3_reuse_hits||!p3_reuse_writes||!p3_reuse_bytes)return 202;
    if(p3_reuse_lookups!=p3_reuse_misses+p3_reuse_hits)return 203;
    p3_reuse_reset();
    for(int i=0;i<200;i++){
        p3_reuse_begin();
        pix[36*1408+6+6*1344]=rnd();
        if(one(16,10,0,1344,0,0,0)||one(16,10,1,1344,0,0,0))return 204;
        if(one(8,10,0,1344,0,0,0)||one(8,10,1,1344,0,0,0))return 205;
    }
    if(p3_reuse_hits!=400||p3_reuse_writes!=400||p3_reuse_bytes!=200*(256+64))return 206;
    p3_epoch=~0u;p3_reuse_begin();
    if(p3_epoch!=1)return 207;
    p3_reuse_end();
    if(p3_epoch)return 208;
    return 19;
}
