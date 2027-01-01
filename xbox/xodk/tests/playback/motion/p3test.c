// SPDX-License-Identifier: LGPL-2.1-or-later
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#define av_always_inline inline __attribute__((always_inline))
#include "p3motion.h"
static uint8_t src[23*1536], dst[23*1536], ref[23*1536];
typedef void (*op)(uint8_t*, const uint8_t*, ptrdiff_t, int);
int main(void)
{
    const int pitches[]={19,32,63,672,704,1280,1344,1408};
    const op ops[2][3]={{p3_put8,p3_fy8,p3_ry8},{p3_put16,p3_fy16,p3_ry16}};
    unsigned seed=73, count=0;
    for (unsigned i=0;i<sizeof src;i++)
        src[i]=(seed=seed*1664525+1013904223)>>24;
    for(int w=8;w<=16;w+=8)
    for(int mode=0;mode<3;mode++)
    for(int h=0;h<=17;h++)
    for(int j=0;j<8;j++)
    for(int k=0;k<32;k++) {
        const int pitch=pitches[j], stride=k%2 ? -pitch : pitch;
        const int s=k+(stride<0?18*pitch:0), d=(k*13%32)+(stride<0?18*pitch:0);
        memset(dst,0xac,sizeof dst);
        memset(ref,0xac,sizeof ref);
        for(int y=0;y<h;y++)
        for(int x=0;x<w;x++) {
            int i=s+y*stride+x;
            ref[d+y*stride+x]=mode?(src[i]+src[i+stride]+(mode==2))/2:src[i];
            count++;
        }
        ops[w/8-1][mode](dst+d,src+s,stride,h);
        if(memcmp(dst,ref,sizeof dst)){printf("bad %d %d %d %d %d\n",w,mode,h,j,k);return 1;}
    }
    for(int a=0;a<256;a++)
    for(int b=0;b<256;b++) {
        memset(src,a,16);
        memset(src+16,b,16);
        p3_fy16(dst,src,16,1);
        for(int i=0;i<16;i++)if(dst[i]!=(a+b)/2)return 2;
        p3_ry16(dst,src,16,1);
        for(int i=0;i<16;i++)if(dst[i]!=(a+b+1)/2)return 3;
    }
    printf("PASS %u randomized pixels + all 65536 byte pairs\n",count);
}
