// SPDX-License-Identifier: LGPL-2.1-or-later
// Freestanding 32-bit Windows test. Link actual target COFF objects unchanged
// except renaming reference exports. Return 19 on success.
__attribute__((dllimport,stdcall)) void *GetStdHandle(unsigned);
__attribute__((dllimport,stdcall)) int WriteFile(void*,const void*,unsigned,unsigned*,void*);
typedef unsigned char byte;
typedef void (*transform)(byte *,int,short*);
extern void prior_ff_simple_idct_add_mmx(byte *,int,short*);
extern void prior_ff_simple_idct_put_mmx(byte *,int,short*);
extern void prior_ff_simple_idct_mmx(short*);
extern void ff_simple_idct_add_mmx(byte *,int,short*);
extern void ff_simple_idct_put_mmx(byte *,int,short*);
extern void ff_simple_idct_mmx(short*);
typedef struct {int put;short coeff[64];byte pred[64];} Sample;
_Static_assert(sizeof(Sample)==196,"format");
extern const Sample samples[];
#include "ranges.h"
static inline unsigned stamp(void) {
    unsigned t;
    __asm__ volatile("xorl %%eax,%%eax; cpuid; rdtsc":"=a"(t)::"ebx","ecx","edx","memory","cc");
    return t;
}
static int x87_empty(void) {
    unsigned short state[16] __attribute__((aligned(16)));
    __asm__ volatile("fnstenv %0\n\tfldenv %0":"+m"(state)::"memory");
    return state[4]==65535;
}
static unsigned seed=14361231u;
static unsigned rng(void) {
    unsigned t=seed;
    t^=t<<13;t^=t>>17;t^=t<<5;
    return seed=t;
}
#define ALIGN __attribute__((aligned(32)))
static byte a[512] ALIGN,b[512] ALIGN;
static short u[96] ALIGN,v[96] ALIGN;
static transform const f[2][2]={{prior_ff_simple_idct_add_mmx,prior_ff_simple_idct_put_mmx},{ff_simple_idct_add_mmx,ff_simple_idct_put_mmx}};
static int check(const Sample* s,int op,int idx){
    int stride=8+(idx&31);
    int head=32+((idx>>5)&15);
    if(idx&512){head+=7*stride;stride=-stride;}
    int pos=8+((idx>>10)&7);
    for(int i=0;i<512;i++)a[i]=b[i]=(byte)(i*73+idx);
    for(int i=0;i<8;i++)for(int j=0;j<8;j++)a[head+i*stride+j]=b[head+i*stride+j]=s->pred[i*8+j];
    for(int i=0;i<96;i++)u[i]=v[i]=(short)(idx+3*i);
    for(int i=0;i<64;i++)u[i+pos]=v[i+pos]=s->coeff[i];
    if(op==2){
        prior_ff_simple_idct_mmx(u+pos);
        ff_simple_idct_mmx(v+pos);
    }else{
        f[0][op](a+head,stride,u+pos);
        f[1][op](b+head,stride,v+pos);
    }
    if(!x87_empty())return 91;
    for(int i=0;i<96;i++)if(u[i]!=v[i])return 100+op;
    for(int i=0;i<512;i++)if(a[i]!=b[i])return 110+op;
    return 0;
}
#define VALIDATE(s,op,i) do{int r=check(s,op,i);if(r)return r*1000000+i;}while(0)
static int synthetic(void) {
    Sample s;
    for(int i=0;i<262144;i++){
        unsigned mask=i&15u;
        for(int j=0;j<64;j++){
            unsigned p=rng();s.pred[j]=(byte)(p>>24);
            short x=0;
            if(i<65536) {
                if(j==0)x=(short)i;
            }else if(i<131072){
                if(j==0)x=(short)i;
                if(j==2)x=(short)p;
            }else if(i<196608){
                if(j==(i&63))x=(short)p;
            }else if(mask&(1u<<(j/16))) {
                x=(short)(i&32 ? ((int)(p&4095)-2048) : p);
                if(i&64)x=(p&1)?32767:-32768;
                if((i&128) && (p&2))x=0;
            }
            s.coeff[j]=x;
        }
        VALIDATE(&s,0,i);
        VALIDATE(&s,1,i);
        VALIDATE(&s,2,i);
    }
    return 0;
}
#define TRIALS 13
#define REPEAT 2
static unsigned timings[RANGES][3][TRIALS][2];
static __attribute__((noinline)) unsigned run(int range,int variant,int filter){
    unsigned t=stamp();
    transform const *table=f[variant];
    for(int rep=0;rep<REPEAT;rep++)for(int i=ranges[range];i<ranges[range+1];i++){
        const Sample *s=samples+i;
        if(filter<2 && s->put!=filter)continue;
        for(int j=0;j<64;j++)u[j]=s->coeff[j];
        table[s->put](a,32,u);
    }
    return stamp()-t;
}
int checkloop(void){
    int rc=synthetic();
    if(rc)return rc;
    for(int i=0;i<ranges[RANGES];i++){
        VALIDATE(samples+i,0,i);VALIDATE(samples+i,1,i);
    }
    for(int i=0;i<RANGES;i++)for(int j=0;j<3;j++){
        run(i,0,j);run(i,1,j);
        for(int k=0;k<TRIALS;k++){
            unsigned *p=timings[i][j][k];
            p[k&1]=run(i,k&1,j);p[1-(k&1)]=run(i,1-(k&1),j);
        }
    }
    unsigned bytes=0;
    int ok=WriteFile(GetStdHandle((unsigned)-11),timings,sizeof(timings),&bytes,0);
    return ok&&bytes==sizeof(timings)?19:5;
}
