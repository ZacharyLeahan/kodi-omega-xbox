/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Isolated x86 host tests for the FFmpeg n9.1 early reference path.
 * Compares a sampled cache-line set against an independent pixel enumeration.
 */
#include "h264dec.h"
#include "h264data.h"
#include "mpegutils.h"
#include "early.h"
void audited(const H264Context *, const H264SliceContext *, unsigned);
static int route;
void old_ff_h264_hl_decode_mb(const H264Context *h, H264SliceContext *s)
{ route = h && s ? 1 : 3; }
void quiet_ff_h264_hl_decode_mb(const H264Context *h, H264SliceContext *s)
{ route = h && s ? 2 : 3; }

enum { Y=1408*720,C=704*360,SPAN=Y+C*2, MAX_HINTS=128 };
static unsigned char bytes[2][SPAN] __attribute__((aligned(32)));
static H264Context h;
static H264SliceContext s;
static H264Picture refpic[2];
static SPS sps;
static AVCodecContext context;
static uint32_t types[81*45];
static uint16_t slices[81*45];
static int16_t mv[2][320*180][2];
static int8_t refs[2][4*81*45];
static unsigned seed=0xa1f36db1, n, m, overflow;
static uintptr_t predicted[MAX_HINTS], observed[MAX_HINTS];
static unsigned rnd(void) {
    seed^=seed<<13;
    seed^=seed>>17;
    seed^=seed<<5;
    return seed;
}
void xb_audit(const uint8_t *p) {
    const uintptr_t z=(uintptr_t)p;
    unsigned offset=(unsigned)(z-(uintptr_t)&bytes[0]);
    if (offset>=2*SPAN || n>=MAX_HINTS) {++overflow;return;}
    if (offset>=SPAN)offset-=SPAN;
    if (offset<Y) {
        if ((offset%1408)>=1280)++overflow;
    } else {
        if (((offset-Y)%704)>=640)++overflow;
    }
    observed[n++]=z>>5;
}
static int same(void) {
    if (overflow || n!=m)return 0;
    for(unsigned i=0;i<n;++i) {
        unsigned k=0;
        while(k<m && predicted[k]!=observed[i])++k;
        if(k>=m)return 0;
        predicted[k]=0;
    }
    return 1;
}
static void oracle(int list, unsigned plane,int x,int y,int w,int rows,int reuse) {
    unsigned pitch=plane?704:1408;
    uint8_t *base=bytes[list]+(plane?Y+C*(plane-1):0);
    for (int j=0;j<rows;++j) {
        uintptr_t old=0;
        for (int i=0;i<w;++i) {
            uintptr_t line=(uintptr_t)(base+pitch*(j+y)+x+i)>>5;
            if(line==old)continue;
            old=line;
            if(reuse) {
                /* Compare each current line to every central pixel of the
                 * left block, including odd integer luma origins. */
                int found=0;
                const int previous=plane ? (reuse-1)/2 : reuse-1;
                for(int a=0;a<w;++a) {
                    uintptr_t prev=(uintptr_t)(base+pitch*(j+y)+previous+a)>>5;
                    if (prev==line)found=1;
                }
                if (found)continue;
            }
            if (m>=MAX_HINTS){++overflow;return;}
            predicted[m++]=line;
        }
    }
}
static unsigned exercise(void) {
    unsigned accepted=0,dropped=0,suppressed=0;
    h.avctx=&context;
    h.ps.sps=&sps;
    h.mb_width=80;
    h.mb_height=45;
    h.mb_stride=81;
    h.b_stride=320;
    h.cur_pic.mb_type=types;
    h.slice_table=slices;
    s.slice_num=2;
    for(int l=0;l<2;l++){
        h.cur_pic.motion_val[l]=mv[l];
        h.cur_pic.ref_index[l]=refs[l];
    }
    for (unsigned i=0; i<65536; ++i) {
        unsigned k=rnd()%50;
        n=m=overflow=0;
        p3_mask=k==45 ? 0 : k==46 ? 1 : k==47 ? 6 : 2+rnd()%4;
        p3_selected=0;
        h.picture_structure=k==20?PICT_TOP_FIELD:PICT_FRAME;
        h.mb_aff_frame=k==21;
        s.mb_field_decoding_flag=k==22;
        h.pixel_shift=k==23;
        sps.chroma_format_idc=k==24?2:1;
        s.mb_x=k==25?80:k==26?-1:(int)(rnd()%80);
        s.mb_y=k==27?45:k==28?-1:(int)(rnd()%45);
        context.active_thread_type=k==29;
        s.list_count=k==30?0:k==31?3:2;
        s.linesize=k==32?1344:1408;
        s.uvlinesize=k==33?672:704;
        const int reuse=k==7 || k>=48;
        if (reuse) {
            s.mb_x=k==7 ? 1+rnd()%79 : 4;
            p3_mask=4;
        }
        s.mb_xy=s.mb_y*81+s.mb_x;
        int w=k==1||k==3?8:16,ht=k==2||k==3?8:16;
        int type=k==1?MB_TYPE_8x16:k==2?MB_TYPE_16x8:
                 k==3||k==34?MB_TYPE_8x8:k==35?MB_TYPE_INTRA4x4:MB_TYPE_16x16;
        unsigned lists=1+rnd()%3;
        int bits=lists==1?MB_TYPE_L0:lists==2?MB_TYPE_L1:MB_TYPE_L0L1;
        if (k!=35)type|=bits;
        if (k==8)type|=MB_TYPE_SKIP;
        s.sub_mb_type[0]=(k==34?MB_TYPE_8x8:MB_TYPE_16x16)|bits;
        if (s.mb_xy>=1 && s.mb_xy < 81*45) {
            slices[s.mb_xy-1]=reuse?2:1;
            types[s.mb_xy-1]=MB_TYPE_16x16|MB_TYPE_L0L1;
        }
        for(int list=0;list<2;++list) {
            unsigned j=reuse?0:rnd()%3;
            H264Ref *r=&s.ref_list[list][j];
            r->parent=k==36?0:&refpic[list];
            refpic[list].field_picture=k==37;
            refpic[list].invalid_gap=k==38;
            r->reference=k==39?PICT_TOP_FIELD:PICT_FRAME|((rnd()&1)?DELAYED_PIC_REF:0);
            r->linesize[0]=k==40?1344:1408;
            r->linesize[1]=k==41?640:704;
            r->linesize[2]=704;
            r->data[0]=k==42?0:bytes[list];
            r->data[1]=bytes[list]+Y+(k==43);
            r->data[2]=k==44?0:bytes[list]+Y+C;
            s.ref_count[list]=k==15?0:k==16?17:3;
            s.ref_cache[list][scan8[0]]=k==17?-2:k==18?16:k==19?127:(int)j;
            int dx=reuse?0:k==9?32767:k==10?-32768:(int)(rnd()%273)-136;
            int dy=reuse?0:k==11?32767:k==12?-32768:(int)(rnd()%273)-136;
            if (k==13)dx=4*(1280-w-16*s.mb_x);
            if (k==14)dy=4*(720-ht-16*s.mb_y);
            s.mv_cache[list][scan8[0]][0]=dx;
            s.mv_cache[list][scan8[0]][1]=dy;
            int x=s.mb_x*16+((dx+32768)/4-8192);
            int y=s.mb_y*16+((dy+32768)/4-8192);
            if (k>=15 && k<=47)continue;
            if (k==8 && p3_mask==5)continue;
            if ((lists&(1u<<list))==0 || x<0 || y<0 || x+w>1280 || y+ht>720)continue;
            int full=p3_mask==3 || p3_mask==4;
            int previous=0;
            if (reuse){
                int advance=k==48 ? 1 : k==49 ? 3 : 0;
                mv[list][s.mb_y*1280+s.mb_x*4-1][0]=4*advance;
                previous=x-16+advance+1;
            }
            oracle(list,0,x,y,w,full?ht:8,previous);
            if(full){
                oracle(list,1,x/2,y/2,w/2,ht/2,previous);
                oracle(list,2,x/2,y/2,w/2,ht/2,previous);
            }
        }
        audited(&h,&s,type);
        if(!same())return 100+k;
        unsigned selected=p3_selected;
        p3_selected=0;
        xb_early(&h,&s,type);
        if (selected!=p3_selected || (n>0 && selected!=p3_mask))return 200+k;
        if(k==7 && n==0)++suppressed;
        if(n>0)++accepted;else ++dropped;
        if(p3_mask<=5){
            ff_h264_hl_decode_mb(&h,&s);
            if(route!=((p3_mask==0 || p3_mask==5)?1:2))return 300+k;
        }
    }
    if(accepted<7500 || dropped<30000 || suppressed<300)return 400;
    return 0x100000+accepted;
}
int entry(void){return exercise();}
