// SPDX-License-Identifier: LGPL-2.1-or-later
#define entry legacy_tests
#include "validate.c"
#undef entry
#define SIZE (20*768)
static uint8_t src[SIZE] __attribute__((aligned(32)));
static uint8_t out[SIZE] __attribute__((aligned(32)));
static uint8_t ref[SIZE] __attribute__((aligned(32)));
static int x87_ok(void){
    int v;
    __asm__ volatile("fld1; fld1; faddp; fistpl %0":"=m"(v)::"memory");
    return v==2;
}
int verify(void) {
    int rc=legacy_tests();
    if (rc!=19)return rc;
    H264ChromaContext c,r;
    ff_h264chroma_init(&r,8);
    ff_h264chroma_init_x86(&c,8);
    for(int run=0;run<64;run++){
        int stride=(run&1)?672:640;
        int h=(run%4==0)?4:(run%4==1)?16:8;
        int pos=128+(run&15);
        if(run&16){pos+=(h+1)*stride;stride=-stride;}
        int spos=pos+32+(run%31);
        for(int i=0;i<SIZE;i++){
            int yy=i/((run&1)?672:640);
            unsigned code=((yy&1)<<1)|(i&1);
            src[i]=run<16?((run>>code)&1)*255:run<32?(random_byte()&1)*255:random_byte();
            out[i]=ref[i]=random_byte();
        }
        for(int avg=0;avg<2;avg++){
            h264_chroma_mc_func f=(avg?c.avg_h264_chroma_pixels_tab:c.put_h264_chroma_pixels_tab)[0];
            h264_chroma_mc_func g=(avg?r.avg_h264_chroma_pixels_tab:r.put_h264_chroma_pixels_tab)[0];
            for(int phase=0;phase<64;phase++){
                f(out+pos,src+spos,stride,h,phase&7,phase>>3);
                if(!x87_ok())return 50000+phase;
                g(ref+pos,src+spos,stride,h,phase&7,phase>>3);
                for(int i=0;i<SIZE;i+=4)
                    if(*(uint32_t*)(out+i)!=*(uint32_t*)(ref+i))
                        return 100000+run*1000+avg*100+phase;
            }
        }
    }
    // Each row (or column) packs four ordered pairs, with every 8-bit
    // combination over 2,048 blocks. Validate the adjacent lanes too.
    for(int avg=0;avg<2;avg++){
        h264_chroma_mc_func f=(avg?c.avg_h264_chroma_pixels_tab:c.put_h264_chroma_pixels_tab)[0];
        h264_chroma_mc_func g=(avg?r.avg_h264_chroma_pixels_tab:r.put_h264_chroma_pixels_tab)[0];
        for(int axis=0;axis<2;axis++)for(int w=0;w<8;w++)for(int block=0;block<2048;block++) {
            int x=axis?0:w,y=axis?w:0;
            for(int lane=0;lane<32;lane++){
                int t=block*32+lane;
                int pos=axis?(lane>>2)+2*(lane&3)*16:(lane>>2)*16+2*(lane&3);
                src[pos]=t>>8;
                src[pos+(axis?16:1)]=t&255;
            }
            for(int i=0;i<144;i++)out[i]=ref[i]=random_byte();
            f(out,src,16,8,x,y);g(ref,src,16,8,x,y);
            for(int i=0;i<144;i++)if(out[i]!=ref[i])return 300000+avg*100000+axis*30000+w*3000+block;
        }
    }
    return 19;
}
