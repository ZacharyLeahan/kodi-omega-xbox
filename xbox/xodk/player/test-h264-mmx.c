// SPDX-License-Identifier: LGPL-2.1-or-later
// Build on x86 with -I pointing to the patched FFmpeg libavcodec directory.
// Check rounding, saturation, strides, alignment, and untouched bytes against scalar formulas.
#include "xbox_h264_mmx.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static int fir(const uint8_t *p,int s)
{
    return (p[0]+p[s])*20-(p[-s]+p[2*s])*5+p[-2*s]+p[3*s];
}
static int clip(int x) { return x<0?0:x>255?255:x; }
int main(void){
    static const int k[6]={1,-5,20,20,-5,1};
    uint8_t src[32*32],dst[32*32],ref[32*32];
    unsigned rnd=1;
    int count=0;
    for(int t=0;t<4096;t++){
        for(int i=0;i<sizeof(src);i++){
            rnd=rnd*1664525u+1013904223u;
            src[i]=(t%4==0)?(rnd>>31)*255:rnd>>24;
        }
        const int ss=19+(t%9);
        uint8_t *p=src+ss*3+3+t%4;
        if(t<64) for(int i=-2;i<4;i++)for(int j=-2;j<4;j++)
            p[i*ss+j]=(((t>>(i+2))&1)^(k[j+2]<0))*255;
        for(int op=0;op<67;op++){
            const int ds=op>=3?ss:9+t%12;
            const int x=(op-3)&7,y=(op-3)>>3;
            memset(dst,0x35,sizeof(dst));
            memset(ref,0x35,sizeof(ref));
            const int h=op<3?8:2<<(t%3);
            if(op<2)xbox_luma(dst+1,p,ds,ss,op?ss:1);
            else if(op==2)xbox_luma_hv(dst+1,p,ds,ss);
            else xbox_chroma(dst+1,p,ss,h,x,y);
            for(int i=0;i<h;i++)for(int j=0;j<8;j++){
                uint8_t *a=p+i*ss+j;
                int v=0;
                if(op<2)v=(fir(a,op?ss:1)+16)>>5;
                else if(op==2){
                    for(int z=0;z<6;z++)v+=k[z]*fir(a+(z-2)*ss,1);
                    v=(v+512)>>10;
                }else v=((8-x)*(8-y)*a[0]+x*(8-y)*a[1]+(8-x)*y*a[ss]+x*y*a[ss+1]+32)>>6;
                ref[1+i*ds+j]=clip(v);count++;
            }
            if(memcmp(dst,ref,sizeof(dst))){printf("FAIL %d %d\n",t,op);return 1;}
        }
    }
    for (int t=0;t<8192;t++) {
        int w=(t&1)?16:8, h=8, d=(t/2)%8, wd=(int)(rnd%257)-128;
        rnd=rnd*1664525u+1013904223u;
        int ws=(int)(rnd%257)-128;
        int offset=(int)((rnd>>16)%256)-128;
        for (int bi=0;bi<=1;bi++){
            int add=bi?((offset*2+1)*(1<<d)):(offset*(1<<d)+((1<<d)>>1));
            for(int i=0;i<sizeof(src);i++){
                rnd=rnd*1664525u+1013904223u;
                src[i]=rnd>>24;dst[i]=ref[i]=rnd>>11;
            }
            if (bi) xbox_biweight(dst+1,src+1,24,w,h,d,wd,ws,add);
            else xbox_weight(dst+1,24,w,h,d,wd,add);
            for(int i=0;i<h;i++)for(int j=0;j<w;j++){
                int n=1+i*24+j;
                ref[n]=clip((ref[n]*wd+(bi?src[n]*ws:0)+add)>>(d+bi));count++;
            }
            if(memcmp(dst,ref,sizeof(dst))){printf("weight mismatch %d %d\n",t,bi);return 1;}
        }
    }

    for (int t=0;t<1024;t++) {
        int n=(t&1)?8:16, h=n+5;
        int ds=(t&2)?-27:27,ss=(t&4)?-29:29;
        int d=(t>>3)%16+(ds<0?(h-1)*27:0),s=(t>>7)%8+(ss<0?(h-1)*29:0);
        memset(dst,0x35,sizeof(dst));
        memset(ref,0x35,sizeof(ref));
        xbox_copy_pixels(dst+d,src+s,ds,ss,n,h);
        for (int i=0;i<h;i++)memcpy(ref+d+i*ds,src+s+i*ss,n);
        count+=h*n;
        if(memcmp(dst,ref,sizeof(dst))){printf("copy mismatch %d\n",t);return 1;}
    }
    printf("%d reference pixels and guards passed\n",count);
}
