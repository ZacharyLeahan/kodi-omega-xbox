/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Isolated i686 exercise of the same direct predictor against FFmpeg n9.1.
 * H264Context fields and macroblock geometry follow h264_mvpred.h.
 */
#define CABAC(h) 1
#include "h264dec.h"
#include "h264data.h"
#include "h264_mvpred.h"
#include <stdint.h>

int probe_avc(const H264Context *, H264SliceContext *);
void *memset(void *p,int c,size_t n) {
    volatile uint8_t *v=p;
    for(size_t i=0;i<n;i++)v[i]=(uint8_t)c;
    return p;
}
void *memcpy(void *p,const void *s,size_t n) {
    volatile uint8_t *v=p;
    const uint8_t *src=s;
    for(size_t i=0;i<n;i++)v[i]=src[i];
    return p;
}
static int same(const void *a,const void *b,size_t n) {
    for (size_t i=0;i<n;i++)
        if (((const uint8_t *)a)[i]!=((const uint8_t *)b)[i])return 0;
    return 1;
}
static uint32_t state=0x27182818;
static unsigned next(void){
    state^=state<<13;
    state^=state>>17;
    state^=state<<5;
    return state;
}

enum {W=7, S=W+1, N=S*8};
typedef struct Rows {
    int16_t mv[2][16*N][2] __attribute__((aligned(16)));
    uint8_t mvd[2][8*N][2] __attribute__((aligned(16)));
    int8_t refs[2][4*N];
    uint8_t direct[4*N];
} Rows;

static AVCodecContext context;
static SPS sps;
static PPS pps;
static H264Context h;
static H264SliceContext sl;
static H264Picture colocated;
static Rows original, candidate, other;
static uint32_t mb2b[N],mb2br[N],types[N],coltype[N];
static uint16_t slices[N];
static void attach(Rows *r) {
    for (int n=0;n<2;n++){
        h.cur_pic.motion_val[n]=r->mv[n];
        h.cur_pic.ref_index[n]=r->refs[n];
        sl.mvd_table[n]=r->mvd[n];
    }
    h.direct_table=r->direct;
}
static void setup(void) {
    h.avctx=&context;
    h.ps.sps=&sps;
    h.ps.pps=&pps;
    h.mb_width=W;
    h.mb_height=8;
    h.mb_stride=S;
    h.b_stride=W*4;
    h.picture_structure=PICT_FRAME;
    h.mb2b_xy=mb2b;
    h.mb2br_xy=mb2br;
    h.cur_pic.mb_type=types;
    h.slice_table=slices;
    colocated.mb_type=coltype;
    sl.slice_num=1;
    sl.slice_type_nos=AV_PICTURE_TYPE_B;
    sl.list_count=2;
    sl.direct_spatial_mv_pred=1;
    sl.ref_list[1][0].parent=&colocated;
    sl.ref_list[1][0].reference=3;
    for (int n=0;n<2;n++){
        sl.ref_count[n]=2;
        colocated.motion_val[n]=other.mv[n];
        colocated.ref_index[n]=other.refs[n];
    }
    for(int i=0;i<N;i++){
        mb2b[i]=(i%S)*4+(i/S)*16*W;
        mb2br[i]=(i%(2*S))*8;
        types[i]=MB_TYPE_16x16|MB_TYPE_L0L1;
        slices[i]=1;
    }
    for(unsigned i=0;i<sizeof(original);i++)((uint8_t*)&original)[i]=next();
}
static int exercise(void) {
    unsigned hits=0,misses=0;
    setup();
    for (unsigned trial=0;trial<131072;trial++){
        sl.mb_x=1+next()%(W-1);
        sl.mb_y=1+next()%7;
        const int xy=sl.mb_xy=sl.mb_y*S+sl.mb_x;
        const int l=xy-1,t=xy-S,r=t+1,origin=mb2b[xy];
        types[l]=types[t]=MB_TYPE_16x16|MB_TYPE_L0L1;
        types[r]=MB_TYPE_16x16|((next()%3+1)==1 ? MB_TYPE_L0 : (next()&1 ? MB_TYPE_L1 : MB_TYPE_L0L1));
        slices[l]=slices[t]=1;
        slices[r]=sl.mb_x==W-1?0:1;
        unsigned kind=next()%20;
        coltype[xy]=kind==0?MB_TYPE_8x8|MB_TYPE_L0:kind==1?MB_TYPE_INTRA4x4:MB_TYPE_16x16|MB_TYPE_L0;
        h.x264_build=(next()&1)?33:34;
        colocated.long_ref=(next()&7)==0;
        colocated.field_picture=kind==2;
        sl.direct_spatial_mv_pred=kind!=3;
        if(kind==4)slices[l]=0;
        if(kind==5)slices[t]=0;
        if(kind==6)types[l]=MB_TYPE_16x16|MB_TYPE_L0;
        for(int list=0;list<2;list++){
            original.refs[list][4*l+1]=(kind==7);
            original.refs[list][4*t+2]=(kind==8);
            original.refs[list][4*r+2]=(int)(next()%3)-1;
            other.refs[list][4*xy]=(int)(next()%3)-1;
            for(int component=0;component<2;component++){
                int16_t a=kind==9?0:(int16_t)next();
                original.mv[list][origin-1][component]=a;
                original.mv[list][origin-W*4][component]=kind<=11?a:(int16_t)next();
                original.mv[list][origin-W*4+4][component]=(int16_t)next();
                other.mv[list][origin][component]=(int)(next()%5)-2;
            }
        }
        memcpy(&candidate,&original,sizeof(original));
        attach(&candidate);
        int actual=probe_avc(&h,&sl);
        if(!actual){
            if (!same(&candidate,&original,sizeof(original)))return 11;
            ++misses;
            continue;
        }
        if(kind>=3 && kind<=8)return 12;
        ++hits;
        uint32_t motion[2][16],refs[2][4];
        for(int list=0;list<2;list++){
            for(int y=0;y<4;y++){
                refs[list][y]=AV_RN32A(sl.ref_cache[list]+scan8[0]+y*8);
                for(int x=0;x<4;x++)
                    motion[list][y*4+x]=AV_RN32A(sl.mv_cache[list][scan8[0]+y*8+x]);
            }
        }
        attach(&original);
        int expected=MB_TYPE_SKIP|MB_TYPE_DIRECT2|MB_TYPE_L0L1;
        fill_decode_neighbors(&h,&sl,expected);
        fill_decode_caches(&h,&sl,expected);
        ff_h264_pred_direct_motion(&h,&sl,&expected);
        expected|=MB_TYPE_SKIP;
        write_back_motion(&h,&sl,expected);
        if (actual!=expected)return 13;
        if (!same(&candidate,&original,sizeof(original)))return 14;
        for(int list=0;list<2;list++){
            for(int y=0;y<4;y++){
                if (refs[list][y]!=AV_RN32A(sl.ref_cache[list]+scan8[0]+y*8))return 15;
                for(int x=0;x<4;x++)
                    if(motion[list][y*4+x]!=AV_RN32A(sl.mv_cache[list][scan8[0]+y*8+x]))return 16;
            }
        }
    }
    if(hits<50000||misses<30000)return 17;
    int two;
    __asm__ volatile ("fld1; fld1; faddp; fistpl %0" : "=m"(two) :: "st","st(1)");
    return two==2?(int)(0x100000+hits):18;
}
int entry(void){return exercise();}
