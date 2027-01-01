// SPDX-License-Identifier: LGPL-2.1-or-later
// Link against the matching FFmpeg n9.1 generic hpeldsp.o, with x86asm disabled.
#include <stdio.h>
#include <string.h>
#include "libavcodec/hpeldsp.h"
#include "p3motion.h"

static uint8_t src[23*1536], dst[23*1536], ref[23*1536];
int main(void)
{
    const int pitches[] = {32,64,672,704,1280,1344,1408};
    const op_pixels_func ops[2][3] = {
        {p3_put8,p3_fy8,p3_ry8}, {p3_put16,p3_fy16,p3_ry16}};
    HpelDSPContext c;
    unsigned seed=529, count=0;
    ff_hpeldsp_init(&c,0);
    for (unsigned i=0;i<sizeof src;i++)
        src[i]=(seed=seed*1664525+1013904223)>>24;
    for(int w=8;w<=16;w+=8)
    for(int mode=0;mode<3;mode++)
    for(int h=4;h<=16;h+=4)
    for(int j=0;j<7;j++)
    for(int k=0;k<32;k++) {
        const int stride=pitches[j], i=w==8, d=(k%2)*16;
        const op_pixels_func reference = mode==1 ? c.put_no_rnd_pixels_tab[i][2]
                                       : c.put_pixels_tab[i][mode==2 ? 2 : 0];
        memset(dst,0xac,sizeof dst);
        memset(ref,0xac,sizeof ref);
        reference(ref+d,src+k,stride,h);
        ops[w/8-1][mode](dst+d,src+k,stride,h);
        count+=w*h;
        if(memcmp(dst,ref,sizeof dst)){
            printf("mismatch %d %d %d %d %d\n",w,mode,h,j,k);return 1;
        }
    }
    printf("PASS %u pixels vs FFmpeg HpelDSPContext and row guards\n",count);
}
