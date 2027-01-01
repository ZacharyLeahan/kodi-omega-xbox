// SPDX-License-Identifier: LGPL-2.1-or-later
typedef struct XboxVLC {
    unsigned char bits, run;
    short level;
} XboxVLC;
#include "run.inc"
static unsigned seed=0x13579bdf;
static unsigned random32(void)
{
    seed=seed*1664525+1013904223;
    return seed;
}
static XboxVLC table[1024];
static unsigned char data[300], scanmap[64];
static short row_a[66], row_b[66];
int checkloop(void)
{
    for (int i=0;i<64;++i) scanmap[i]=(19*i)&63;
    for (unsigned j=0;j<5;j++) {
        for(int i=0;i<1024;i++){
            XboxVLC *v=&table[i];
            v->bits=3+random32()%8;
            v->level=(random32()%1501)-750;
            unsigned r=random32();
            v->run=j==0?1:1+(r%7)+(r%23==0?192:0);
            if(j>1 && r%9==0)v->bits=v->level=v->run=0;
        }
        for (unsigned a=0;a<1024*8*64;a++){
            for(int k=0;k<300;k+=4) {
                unsigned r=random32();
                data[k]=r>>24; data[k+1]=r>>16; data[k+2]=r>>8; data[k+3]=r;
            }
            for(int i=0;i<66;i++)row_a[i]=row_b[i]=(short)0xa55a;
            unsigned pos=8*(random32()%16)+((a>>10)&7);
            unsigned val=(a&1023)<<(22-(pos&7)), k=pos>>3;
            data[k]=val>>24;data[k+1]=val>>16;data[k+2]=val>>8;
            unsigned refpos=pos;
            int index=(a>>13)-1, orig=index;
            unsigned expected;
            for (;;) {
                unsigned key=0;
                for(int b=0;b<10;b++)
                    key=(key<<1)|((data[(refpos+b)>>3]>>(7-((refpos+b)&7)))&1);
                XboxVLC v=table[key];
                expected=(unsigned)(unsigned short)v.level<<16 | ((unsigned)v.run<<8) | v.bits;
                if(!v.bits)break;
                refpos+=v.bits;
                orig+=v.run;
                if(orig>62)break;
                row_a[1+scanmap[orig]]=v.level;
            }
            unsigned got=xbox_read_run(data,&pos,&index,row_b+1,scanmap,table);
            if(got!=expected)return 10;
            if(index!=orig || pos!=refpos)return 11;
            for(int i=0;i<66;i++)if(row_a[i]!=row_b[i])return 12;
        }
    }
    return 19;
}
