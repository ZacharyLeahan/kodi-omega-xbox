// SPDX-License-Identifier: LGPL-2.1-or-later
// Independent 32-bit six-tap oracle and inaccessible pages around each row.
// Host only. The deployed object imports no Win32 functions.
#include "validate_fusion.c"
__attribute__((dllimport,stdcall)) void *VirtualAlloc(void*,unsigned,unsigned,unsigned);
__attribute__((dllimport,stdcall)) int VirtualFree(void*,unsigned,unsigned);
#define PAGE 4096
#define MAX_ROWS 21
#define PITCH (2*PAGE)
static int tap[6]={1,-5,20,20,-5,1};
static int cap(int v){return v<0?0:(v>255?255:v);}
static int filt(const uint8_t *p,int stride){
    int sum=0;
    for(int i=0;i<6;i++)sum+=tap[i]*p[(i-2)*stride];
    return sum;
}
static int expected(const uint8_t *p,int stride,int x,int y){
    int total=0;
    for(int k=0;k<6;k++)total+=tap[k]*filt(p+k-2,stride);
    int hv=cap((total+512)>>10);
    if(y!=2)return (hv+cap((filt(p+(y==3?stride:0),1)+16)>>5)+1)>>1;
    if(x!=2)return (hv+cap((filt(p+(x==3),stride)+16)>>5)+1)>>1;
    return hv;
}
static uint8_t result[PITCH*16] __attribute__((aligned(32)));
static uint8_t start[PITCH*16] __attribute__((aligned(32)));
int guarded_hv(void){
    int rc=checkjoin();
    if(rc!=19)return rc;
    H264QpelContext c;
    ff_h264qpel_init_x86(&c,8);
    int phase[]={6,14};
    uint8_t *block=VirtualAlloc(0,(2*MAX_ROWS+1)*PAGE,0x2000,1);
    if(!block)return 102;
    for(int k=0;k<2;k++){
        int n=16>>k;
        for(int j=0;j<n+5;j++){
            uint8_t *at=block+PAGE+PITCH*j;
            if(VirtualAlloc(at,PAGE,0x1000,4)!=at)return 103;
        }
        for(int trial=0;trial<512;trial++){
            int bottom=(trial&2)!=0;
            int stride=bottom?-PITCH:PITCH;
            uint8_t *p=block+PAGE+((trial&1)?PAGE-n-5:0);
            if(bottom)p+=PITCH*(n+4);
            for(int row=0;row<n+5;row++){
                for(int x=0;x<n+5;x++){
                    int type=trial>>2;
                    int r=(type<4)?((type>>((row+x)&1))&1)*255:
                          (type<8)?((row==type-4||x==type-4)?255:0):
                          (type<16)?((random_byte()&1)*255):random_byte();
                    if(type>=32&&type<34){
                        // Maximize positive/negative 2-D coefficients to force
                        // both PADDsw saturation directions in the second pass.
                        int negCol=(x==1||x==4),negRow=(row==1||row==4);
                        r=((type&1)^negCol^negRow)?0:255;
                    }
                    p[stride*row+x]=r;
                }
            }
            p+=2*stride+2;
            int pos=(bottom?(n-1)*PITCH:0)+16+(trial&15);
            uint8_t *dst=result+pos,*old=start+pos;
            for(int j=0;j<n;j++)for(int i=-8;i<n+8;i++)old[j*stride+i]=random_byte();
            for(int m=0;m<2;m++)for(int avg=0;avg<2;avg++){
                int ph=phase[m];
                for(int j=0;j<n;j++)memcpy(dst+j*stride-8,old+j*stride-8,n+16);
                qpel_mc_func f=(avg?c.avg_h264_qpel_pixels_tab:c.put_h264_qpel_pixels_tab)[k][ph];
                f(dst,p,stride);
                if(!x87_ok())return 104;
                for(int j=0;j<n;j++)for(int i=-8;i<n+8;i++){
                    int d=j*stride+i;
                    int val=old[d];
                    if(i>=0&&i<n){
                        int pred=expected(p+d,stride,ph&3,ph>>2);
                        val=avg?((val+pred+1)>>1):pred;
                    }
                    if(dst[d]!=val)return 500000+trial*1000+k*100+avg*20+ph;
                }
            }
        }
        for(int j=0;j<n+5;j++)if(!VirtualFree(block+PAGE+PITCH*j,PAGE,0x4000))return 105;
    }
    return VirtualFree(block,0,0x8000)?19:106;
}
