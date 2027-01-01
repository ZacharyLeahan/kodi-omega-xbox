// SPDX-License-Identifier: LGPL-2.1-or-later
#define entry test_entry
#include "validate.c"
#undef entry
static uint8_t src[24*1408] __attribute__((aligned(32)));
static uint8_t dst[24*1408] __attribute__((aligned(32)));
static uint8_t ref[24*1408] __attribute__((aligned(32)));
static unsigned check(void) {
    H264QpelContext c,r;
    ff_h264qpel_init_x86(&c,8); ff_h264qpel_init(&r,8);
    for(int k=0;k<=1;k++)for(int avg=0;avg<=1;avg++)for(int p=0;p<=3;p++){
        const qpel_mc_func candidate=(avg?c.avg_h264_qpel_pixels_tab:c.put_h264_qpel_pixels_tab)[k][p];
        const qpel_mc_func reference=(avg?r.avg_h264_qpel_pixels_tab:r.put_h264_qpel_pixels_tab)[k][p];
        for(int test=0;test<128;test++) {
            int stride=(test&64)?1344:1280;
            int start=64+((test>>2)&15);
            if(test&32){start+=15*stride;stride=-stride;}
            for(int i=0;i<(int)sizeof(src);i++){
                src[i]=(test%3)?random_byte():(random_byte()&1)*255;
                dst[i]=ref[i]=random_byte();
            }
            const uint8_t *input=src+start+32+(test&31);
            candidate(dst+start,input,stride);
            int out;
            __asm__ volatile("fld1; fld1; faddp; fistpl %0":"=m"(out)::"memory");
            if(out!=2)return 12;
            reference(ref+start,input,stride);
            for(int i=0;i<(int)sizeof(src);i++)
                if(dst[i]!=ref[i])return 100000+k*10000+avg*1000+p*200+test;
        }
    }
    return 19;
}
int verify(void){unsigned rc=test_entry();if(rc!=19)return rc;return check();}
