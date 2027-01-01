// SPDX-License-Identifier: LGPL-2.1-or-later
#include "validate_chroma.c"
#define BYTES (32*1408)
static uint8_t ysrc[BYTES] __attribute__((aligned(32)));
static uint8_t ya[BYTES] __attribute__((aligned(32)));
static uint8_t yb[BYTES] __attribute__((aligned(32)));
int checkjoin(void){
    int rc=verify();if(rc!=19)return rc;
    H264QpelContext c,r;
    ff_h264qpel_init(&r,8);
    ff_h264qpel_init_x86(&c,8);
    for(int n=0;n<64;n++){
        int stride=(n&1)?1344:1280;
        int pos=4*stride+64+(n&15);
        if(n&32){pos+=15*stride;stride=-stride;}
        for(int i=0;i<BYTES;i++){
            ysrc[i]=n&2?random_byte():(random_byte()&1)*255;
            ya[i]=yb[i]=random_byte();
        }
        for(int k=0;k<2;k++)for(int avg=0;avg<2;avg++)for(int phase=0;phase<16;phase++){
            qpel_mc_func fc=(avg?c.avg_h264_qpel_pixels_tab:c.put_h264_qpel_pixels_tab)[k][phase];
            qpel_mc_func fr=(avg?r.avg_h264_qpel_pixels_tab:r.put_h264_qpel_pixels_tab)[k][phase];
            fc(ya+pos,ysrc+pos+32+((n*3)&31),stride);
            if(!x87_ok())return 63000+phase;
            fr(yb+pos,ysrc+pos+32+((n*3)&31),stride);
            for(int i=0;i<BYTES;i+=4)
                if(*(uint32_t*)(ya+i)!=*(uint32_t*)(yb+i))return 700000+n*1000+k*100+avg*20+phase;
        }
    }
    return 19;
}
