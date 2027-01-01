// SPDX-License-Identifier: GPL-2.0-or-later
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include "libavcodec/h264qpel.h"
#include "libavcodec/h264chroma.h"
extern unsigned p3_mask, p3_selected;
static inline unsigned stamp(void){
 unsigned int r;
 __asm__ volatile("xorl %%eax,%%eax; cpuid; rdtsc":"=a"(r)::"ebx","ecx","edx","memory","cc");
 return r;
}
// Pairs reverse inside each replication. Avoid a branch per row to select the variant.
static unsigned run1(const H264QpelContext *qp,const H264ChromaContext *cp, int t,int avg,int p,
                     unsigned char *out,const unsigned char *ref,int stride,int jitter){
 unsigned tick;
 const unsigned char *ptr[256];
 // Hot (0..31) or 256 dispersed 16x16 tiles straddling distinct row/line boundaries (-1).
 for(int i=0;i<256;i++)ptr[i]=ref+(jitter>=0?jitter:(i*57%632)+(i*163%640)*stride);
 if(t==2){
  h264_chroma_mc_func fn=avg?cp->avg_h264_chroma_pixels_tab[0]:cp->put_h264_chroma_pixels_tab[0];
  int x=p&7,y=p>>3;
  tick=stamp();
  for(int i=0;i<256;i++)fn(out,ptr[i],stride,8,x,y);
 }else{
  qpel_mc_func fn=avg?qp->avg_h264_qpel_pixels_tab[t][p]:qp->put_h264_qpel_pixels_tab[t][p];
  tick=stamp();
  for(int i=0;i<256;i++)fn(out,ptr[i],stride);
 }
 return stamp()-tick;
}
struct entry{unsigned width,pitch,rep,avg,phase,t,a,b;int pos;};
static struct entry result[6200];
void p3_micro(void){
 H264QpelContext q[2]={0}; H264ChromaContext h[2]={0};
 for(int i=0;i<2;i++){
  p3_mask=i?15:0;
  ff_h264qpel_init_x86(&q[i],8);
  ff_h264chroma_init_x86(&h[i],8);
 }
 p3_mask=p3_selected=0;
 uint8_t *raw=malloc(1100000);
 if(!raw)return;
 for(int k=0;k<1100000;k++)raw[k]=(uint8_t)((k*977u^(k>>9))*47u);
 uint8_t *out=(uint8_t*)(((uintptr_t)raw+4095u)&~4095u);
 const uint8_t *src=out+49152+256;
 unsigned n=0;
 int pos[]={0,1,13,23,-1};
 int yph[]={0,1,2,3,4,8,12,6,9,10,11,14},cph[]={9,19,36,43,63};
 for(int pitch=1344;pitch<=1408;pitch+=64)
 for(int t=0;t<=2;t++)
 for(int avg=0;avg<=1;++avg)
 for(int pi=0;pi<(t==2?5:12);pi++){
  int p=(t==2?cph:yph)[pi];
  if(!p && (avg||t)) continue;
  int stride=t==2?pitch/2:pitch;
  for(int u=0;u<5;u++)
  for(int rep=0;rep<10;rep++){
    unsigned zz[2];
    for(int i=0;i<2;i++){
      int j=i^(rep&1);
      zz[j]=run1(&q[j],&h[j],t,avg,p,out,src,stride,pos[u]);
    }
    if(rep && n<6200)result[n++]=(struct entry){t==0?16u:8u,stride,rep,avg,p,t,zz[0],zz[1],pos[u]};
  }
 }
 free(raw);
 FILE*f=fopen("Q:\\micro.bin","wb");
 if(f){fwrite(result,sizeof(*result),n,f);fclose(f);}
}
