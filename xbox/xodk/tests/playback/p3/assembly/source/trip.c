// SPDX-License-Identifier: LGPL-2.1-or-later
#include <stdint.h>
#include <stddef.h>
#include "libavcodec/h264qpel.h"
#include "libavcodec/h264chroma.h"
#include "triplet.h"
void no_qpel(H264QpelContext *c,int b){}
void no_chroma(H264ChromaContext *c,int b){}
void *memset(void *d,int x,size_t n){volatile uint8_t *q=d;while(n--)*q++=x;return d;}
void *memcpy(void *d,const void *s,size_t n){volatile uint8_t *q=d;const uint8_t*r=s;while(n--)*q++=*r++;return d;}
#define N (65536)
static unsigned char input[N] __attribute__((aligned(64))),a[N] __attribute__((aligned(64))),b[N] __attribute__((aligned(64)));
int checktile(void){
 H264QpelContext orig;H264ChromaContext uv;
 ff_h264qpel_init(&orig,8);ff_h264chroma_init(&uv,8);
 const int pitches[]={64,128,320,1280,1344,1408,1472,1536};
 for(unsigned j=0;j<N;j++)input[j]=(j*77u)^(j/15u);
 for(unsigned k=0;k<8;k++)for(int offset=0;offset<64;offset++)for(int sign=-1;sign<2;sign+=2){
  int p=pitches[k]*sign,c=p/2;
  int y=64+(sign<0?-p*15:0);
  int u=32000+(sign<0?-c*7:0),v=48000+(sign<0?-c*7:0);
  memset(a,0xa5,N);memset(b,0xa5,N);
  orig.put_h264_qpel_pixels_tab[0][0](a+y,input+y+offset,p);
  uv.put_h264_chroma_pixels_tab[0](a+u,input+u+offset/2,c,8,0,0);
  uv.put_h264_chroma_pixels_tab[0](a+v,input+v+offset/2,c,8,0,0);
  p3_tile(b+y,b+u,b+v,input+y+offset,input+u+offset/2,input+v+offset/2,p,c);
  for(int i=0;i<N;i++) if(a[i]!=b[i]) return 1;
 }
 return 0;
}
