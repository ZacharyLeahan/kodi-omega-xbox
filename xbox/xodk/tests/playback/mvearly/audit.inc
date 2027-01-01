// SPDX-License-Identifier: LGPL-2.1-or-later
// Offline single-threaded instrumentation. Check a hint against the actual
// reference passed to MC. Do not substitute this hook in hardware objects.
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
int mv_active,mv_frame;
static int nh;
static unsigned long long total,eligible,hints;
static const uint8_t *saved[32];
void mv_note(const uint8_t *p) {
    if(!mv_active)return;
    if(nh>=32)abort();
    saved[nh++]=p;
}
static void validate_mv(MpegEncContext *s,int dir,uint8_t *const *ref){
    if(!mv_active)return;
    if(s->pict_type!=AV_PICTURE_TYPE_P || s->mv_type!=MV_TYPE_16X16 ||
       dir!=0||s->quarter_sample||s->obmc||s->mcsel||!s->progressive_sequence)abort();
    int cbp=0;
    for(int i=0;i<6;i++)cbp=2*cbp+(s->block_last_index[i]>=0);
    total++;
    int dx=s->mv[0][0][0],dy=s->mv[0][0][1];
    int x=s->mb_x*16+(dx>>1),y=s->mb_y*16+(dy>>1);
    int want=0;
#ifdef AUDIT_ALL
    cbp=1;
#endif
    if(cbp&&x>=0&&y>=0&&x+16+(dx&1)<=s->width&&y+16+(dy&1)<=s->height&&
       (x>>1)+8+!!(dx&3)<=s->width/2 && (y>>1)+8+!!(dy&3)<=s->height/2){
        eligible++;
        int moving=abs(dx)>=16||abs(dy)>=16;
        for(int p=0;p<3;p++){
            int n=p?8:16,px=p?(x>>1)+7+!!(dx&3):x+15+(dx&1),py=p?(y>>1):y;
            int stride=s->cur_pic.linesize[p];
            const uint8_t *row=ref[p]+py*stride+px;
#ifdef AUDIT_SMART
            if(!moving && ((uintptr_t)row&31)>=n)continue;
#else
            (void)moving;
#endif
            for(int j=0;j<n;j++){
                if(want>=nh||row+j*stride!=saved[want])abort();
                ++want;
            }
        }
    }
    if(want!=nh)abort();
    hints+=want;
    nh=0;
}
void mv_report(void){
    if(nh)abort();
    fprintf(stderr,"validated,%llu,%llu,%llu\n",total,eligible,hints);
}
