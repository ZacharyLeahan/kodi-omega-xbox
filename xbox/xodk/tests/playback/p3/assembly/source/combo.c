// SPDX-License-Identifier: LGPL-2.1-or-later
// One-worker test harness. Dispatch bit field 0-1 chooses quarter pixel
// implementation, bits 2-4 choose macroblock function before each pass.
#include "libavcodec/h264qpel.h"
#include "libavcodec/h264chroma.h"
#define DECL(prefix) void prefix##ff_h264qpel_init_x86(H264QpelContext*,int); \
 void prefix##ff_h264chroma_init_x86(H264ChromaContext*,int)
DECL(base_);
DECL(strip_);
DECL(rolling_);
unsigned p3_mask,p3_selected,p3_calls[2];
extern void mc0(void),mc1(void),mc2(void),mc3(void),mc4(void),mc5(void),mc6(void);
void (*p3_entry)(void);
void ff_h264qpel_init_x86(H264QpelContext *c,int b) {
    void (*const modes[])(void)={mc0,mc1,mc2,mc3,mc4,mc5,mc6,mc0};
    p3_entry=modes[(p3_mask>>2)&7u];
    base_ff_h264qpel_init_x86(c,b);
    if (b!=8 || !(p3_mask&3u)) return;
    H264QpelContext v=*c;
    if((p3_mask&3)==1)strip_ff_h264qpel_init_x86(&v,b);
    else rolling_ff_h264qpel_init_x86(&v,b);
    for(int i=0;i<2;i++)for(int k=6;k<=14;k+=8){
        if(c->put_h264_qpel_pixels_tab[i][k]!=v.put_h264_qpel_pixels_tab[i][k])p3_selected|=p3_mask&3u;
        c->put_h264_qpel_pixels_tab[i][k]=v.put_h264_qpel_pixels_tab[i][k];
        c->avg_h264_qpel_pixels_tab[i][k]=v.avg_h264_qpel_pixels_tab[i][k];
    }
}
void ff_h264chroma_init_x86(H264ChromaContext *c,int b){
    base_ff_h264chroma_init_x86(c,b);
}
__asm__(".text\n.p2align 4\n.globl _ff_h264_hl_decode_mb\n_ff_h264_hl_decode_mb:\n"
        "incl _p3_calls\njmp *_p3_entry\n");
