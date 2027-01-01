// SPDX-License-Identifier: LGPL-2.1-or-later
// Offline estimator only. Relative block coordinates and allocation sequence,
// no pointers or video payload are exported.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
struct entry_p3 { unsigned key, epoch; };
static struct entry_p3 *p3_seq;
static const uint8_t *p3_base[128];
static unsigned p3_frame,p3_count;
unsigned p3_lost;
#define P3_MAX 1900000u
void p3_seq_reset(void){
    free(p3_seq);p3_seq=malloc(P3_MAX*sizeof(*p3_seq));
    p3_count=p3_lost=p3_frame=0;
    for(int i=0;i<128;i++)p3_base[i]=0;
}
void p3_seq_ref(const uint8_t *base){
    ++p3_frame;
    p3_base[p3_frame&127]=base;
}
void p3_seq_save(void){
    if(p3_seq){
        FILE *f=fopen("Q:\\requests.bin","wb");
        if(f){unsigned hdr[]={p3_count,p3_lost,p3_frame,1};
              fwrite(hdr,sizeof(hdr),1,f);fwrite(p3_seq,sizeof(*p3_seq),p3_count,f);fclose(f);}
        free(p3_seq);p3_seq=0;
    }
}
static __attribute__((noinline)) void p3_request(const uint8_t *base,int x,int y,
                                        int width,int phase,int avg){
    unsigned n=p3_frame;
    if(!p3_seq || p3_count>=P3_MAX || x<0 || x>1279 || y<0 || y>719){p3_lost++;return;}
    while(n && p3_base[n&127]!=base && p3_frame-n<128)n--;
    if(!n || p3_frame-n>=128 || n==p3_frame){p3_lost++;return;}
    p3_seq[p3_count++]=(struct entry_p3){
        (unsigned)x|((unsigned)y<<11)|((unsigned)phase<<21)|((unsigned)(width==16)<<25)|((unsigned)avg<<26),
        (p3_frame<<16)|n};
}
