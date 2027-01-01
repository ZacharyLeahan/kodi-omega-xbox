// SPDX-License-Identifier: LGPL-2.1-or-later
// Extra bilinear cases. Include the existing freestanding test stubs.
#include "validate_chroma.c"

static int test_block(int stride, int h, int off, int so, int end,
                      H264ChromaContext* cc, H264ChromaContext* rr)
{
    const int phases[] = {1,2,3,5,6,7};
    for(int mode=0; mode<2; mode++) {
        h264_chroma_mc_func f=(mode?cc->avg_h264_chroma_pixels_tab:cc->put_h264_chroma_pixels_tab)[0];
        h264_chroma_mc_func g=(mode?rr->avg_h264_chroma_pixels_tab:rr->put_h264_chroma_pixels_tab)[0];
        for(int iy=0; iy<6; iy++) for(int ix=0; ix<6; ix++) {
            int x=phases[ix],y=phases[iy];
            f(out+off,src+so,stride,h,x,y);
            if (!x87_ok()) return 50000+mode*100+x*10+y;
            g(ref+off,src+so,stride,h,x,y);
            for(int i=0;i<end;i+=4)
                if (*(uint32_t*)(out+i)!=*(uint32_t*)(ref+i))
                    return 60000+mode*100+x*10+y;
        }
    }
    return 19;
}

int bilinear(void)
{
    H264ChromaContext cc, rr;
    ff_h264chroma_init(&rr,8);
    ff_h264chroma_init_x86(&cc,8);
    // 32 adjacent byte pairs per block, exhaust byte pairs before XOR.
    // Odd rows invert both components so residuals have
    // either sign. This is a stress set, not every 32-bit neighborhood.
    for (int block=0;block<2048;block++) {
        for(int y=0;y<9;y++) {
            for(int x=0;x<4;x++) {
                int t=block*32+(y%8)*4+x;
                int j=16*y+2*x;
                src[j]=t>>8;
                src[j+1]=t&255;
                if(y&1){src[j]^=255;src[j+1]^=255;}
            }
            src[16*y+8]=random_byte();
        }
        for(int i=0;i<160;i++)out[i]=ref[i]=random_byte();
        int rc=test_block(16,8,16,0,160,&cc,&rr);
        if(rc!=19)return rc;
    }
    // Include the 1408 / 704 surface layout, both orientations, and each
    // possible alignment within a 32-byte line. Guard every destination row.
    const int pitch[]={640,672,704};
    for(int k=0;k<3;k++)for(int h=2;h<=16;h*=2)
    for(int rev=0;rev<2;rev++)for(int phase=0;phase<32;phase++) {
        int step=pitch[k],base=step+(rev?h*step:0);
        for(int i=0;i<SIZE;i++) {
            src[i]=phase&1?random_byte():(random_byte()&1)*255;
            out[i]=ref[i]=random_byte();
        }
        int rc=test_block(rev?-step:step,h,base+phase,base+((phase*13)&31),SIZE,&cc,&rr);
        if(rc!=19)return rc;
    }
    return 19;
}
