// SPDX-License-Identifier: LGPL-2.1-or-later
#include "libavcodec/h264dsp.h"

void ref_init(H264DSPContext *c,int b,int f);
void no_dsp(H264DSPContext *c,int b,int f){}
void av_log(void *x,int n,const char *s,...){ __builtin_trap(); }
int ff_startcode_find_candidate_c(const uint8_t *p,int n) { __builtin_trap(); }
void abort(void) { __builtin_trap(); }
void *memset(void *d,int c,size_t n) {
    volatile unsigned char *q=d;
    while(n--) *q++=c;
    return d;
}
static unsigned gen=713;
static unsigned rnd(void) { gen=1664525*gen+1013904223; return gen>>8; }
#define BYTES 1280
#define BUF __attribute__((aligned(32))) static unsigned char
BUF a[BYTES],b[BYTES],p[BYTES],s[BYTES];
static int equal(void) {
    for (int i=0;i<BYTES;i+=4)
        if (*(const uint32_t*)(a+i)!=*(const uint32_t*)(b+i)) return 0;
    return 1;
}
static int check_mmx_cleanup(void) {
    int out;
    __asm__ volatile("fld1; fld1; faddp; fistpl %0" : "=m"(out)::"memory");
    return out==2;
}
static int test() {
    const int depths[]={8,9,10,12,14};
    const int extreme[]={-128,-127,-64,-1,0,1,16,21,32,43,48,64,127,128};
    const int offsets[]={-256,-255,-129,-128,-1,0,1,127,128,254,255,256};
    H264DSPContext r,t;
    for(int j=0;j<5;j++){
        int depth=depths[j],mask=(1<<depth)-1;
        ref_init(&r,depth,1); ff_h264dsp_init(&t,depth,1);
        int num=j?1024:8192;
        for(int n=0;n<num;n++) {
            int denom=n%8;
            int wd=n<4096 ? extreme[rnd()%14] : (int)(rnd()%257)-128;
            int ws=n<4096 ? extreme[rnd()%14] : (int)(rnd()%257)-128;
            int off=n<4096 ? offsets[rnd()%12] : (int)(rnd()%513)-256;
            int single_off=off>127?127:off<-128?-128:off;
            if(n%4==0) {
                ws=(n/4)%193-64;
                wd=64-ws; denom=5; off=0;
            } else if(n%4==1) {
                ws=(n&8)?48:16; wd=64-ws; denom=5; off=0;
            } else if(n%16==6) {
                wd=128;ws=-128;denom=7;
            } else if(n%16==7) {
                wd=1<<denom;single_off=0;
            }
            for(int i=0;i<BYTES;i+=2) {
                int mask2 = j ? mask : 65535;
                *(uint16_t*)(p+i)=n%9?rnd()&mask2:(rnd()&1)*mask2;
                *(uint16_t*)(s+i)=n%9?rnd()&mask2:(rnd()&1)*mask2;
            }
            int stride=32+2*(n%17),pos=64+2*(n%7);
            int h=(n%6==0)?0:2<<(rnd()%4);
            if(n%19==0){ pos+=stride*15; stride=-stride; }
            for(int k=0;k<4;k++) {
                for(int i=0;i<BYTES;i+=4)
                    *(uint32_t*)(a+i)=*(uint32_t*)(b+i)=*(const uint32_t*)(p+i);
                r.weight_pixels_tab[k](a+pos,stride,h,denom,wd,single_off);
                t.weight_pixels_tab[k](b+pos,stride,h,denom,wd,single_off);
                if(!equal()) return 1000000+100000*j+10000*k+n;
                if(!check_mmx_cleanup())return 31;
                for(int i=0;i<BYTES;i+=4)
                    *(uint32_t*)(a+i)=*(uint32_t*)(b+i)=*(const uint32_t*)(p+i);
                r.biweight_pixels_tab[k](a+pos,s+pos,stride,h,denom,wd,ws,off);
                t.biweight_pixels_tab[k](b+pos,s+pos,stride,h,denom,wd,ws,off);
                if(!equal()) return 2000000+100000*j+10000*k+n;
                if(!check_mmx_cleanup())return 32;
            }
        }
    }
    // Enumerate every ordered 8-bit pair for every implicit weight accepted by this fast path.
    ref_init(&r,8,1);ff_h264dsp_init(&t,8,1);
    for(int ws=-64;ws<=128;ws++)for(int i=0;i<256;i++){
        for(int k=0;k<256;k++){ a[k]=b[k]=i; s[k]=k; }
        r.biweight_pixels_tab[0](a,s,16,16,5,64-ws,ws,0);
        t.biweight_pixels_tab[0](b,s,16,16,5,64-ws,ws,0);
        if(!equal())return 3000000+10000*ws+i;
    }
    return 19;
}
int entry(void){return test();}
