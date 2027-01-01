// SPDX-License-Identifier: LGPL-2.1-or-later
// Freestanding i686 host tests around the same code and FFmpeg definitions as Xbox.
#include <stdint.h>
#include <limits.h>
#include "libavcodec/mpeg4videodec.h"
#include "libavcodec/h263dec.h"
static H263DecContext decoder;
static AVCodecContext av;
static AVFrame frame;
static MPVPicture picture;
static AVBufferRef owner[3];
static uint8_t data[20480] __attribute__((aligned(128)));
/* MV_FRAGMENT */
#if TEST_FRAME
static int mpeg4_decode_mb(H263DecContext *const h) { return h==&decoder ? 7 : -500; }
int ff_h263_decode_frame(AVCodecContext *avctx,AVFrame *f,int *got,AVPacket *pkt)
{
    H263DecContext *h=avctx->priv_data;
    if(h->decode_mb!=xbox_mv_plain)return -3;
    h->decode_mb=xbox_mv_first;
    if(h->decode_mb(h)!=7||h->decode_mb!=mpeg4_decode_mb)return -4;
    return -19;
}
#endif
static void clearbytes(void *p,int n){volatile uint8_t *q=p;while(n--)*q++=0;}
static void setup(int w,int h,int single)
{
    clearbytes(&decoder,sizeof decoder);clearbytes(&frame,sizeof frame);
    clearbytes(&av,sizeof av);clearbytes(owner,sizeof owner);
    MpegEncContext *s=&decoder.c;
    av.priv_data=&decoder;s->avctx=&av;
    frame.format=AV_PIX_FMT_YUV420P;
    frame.width=s->width=w;frame.height=s->height=h;
    picture.f=&frame;s->last_pic.ptr=&picture;
    s->pict_type=AV_PICTURE_TYPE_P;s->progressive_sequence=1;
    s->mv_type=MV_TYPE_16X16;s->mv_dir=MV_DIR_FORWARD;
    for(int p=0;p<3;p++) {
        const int stride=p?40:80,pw=p?(w+1)/2:w,ph=p?(h+1)/2:h;
        frame.linesize[p]=s->last_pic.linesize[p]=s->cur_pic.linesize[p]=stride;
        frame.data[p]=s->last_pic.data[p]=data+6144*p+32;
        int i=single?0:p;
        frame.buf[i]=owner+i;
        owner[i].data=data+6144*i;
        owner[i].size=(p-i)*6144+32+(ph-1)*stride+pw;
    }
}
static int plan(XboxMvPlan *out,int cbp) {
#if TEST_FRAME
    if(xbox_mv_first(&decoder)!=7||decoder.decode_mb!=mpeg4_decode_mb)return 0;
#endif
    return xbox_mv_plan(out,&decoder.c,cbp);
}
static int floordiv(int v,int shift) {
    // x86 idiv by power of two with truncation corrected for negative fractions.
    int d=1<<shift;
    return v/d-((v<0)&&(v&(d-1)));
}
static int address_check(int bx,int by,int dx,int dy)
{
    MpegEncContext *s=&decoder.c;
    s->mb_x=bx;s->mb_y=by;
    s->mv[0][0][0]=dx;s->mv[0][0][1]=dy;
    int x=bx*16+floordiv(dx,1),y=by*16+floordiv(dy,1);
    int u=bx*8+floordiv(dx,2),v=by*8+floordiv(dy,2);
    int right=x+15+!!(dx%2),bottom=y+15+!!(dy%2);
    int end=u+7+!!(dx%4),low=v+7+!!(dy%4);
    int ok=bx>=0&&by>=0&&x>=0&&y>=0&&right<s->width&&bottom<s->height;
#if XBOX_MV_CHROMA
    ok=ok&&u>=0&&v>=0&&end<(s->width+1)/2&&low<(s->height+1)/2;
#else
    (void)end;(void)low;
#endif
    XboxMvPlan z;
    if(plan(&z,1)!=ok)return 120;
    if(!ok)return 0;
    if(z.ys!=80||z.y!=frame.data[0]+80*y+right)return 121;
    for(int r=0;r<16;r++)if(z.y[r*z.ys]!=frame.data[0][80*(y+r)+right])return 122;
#if XBOX_MV_CHROMA
    if(z.cs!=40||z.u!=frame.data[1]+40*v+end||z.v!=frame.data[2]+40*v+end)return 123;
    for(int r=0;r<8;r++)if(z.u[r*z.cs]!=frame.data[1][40*(v+r)+end]||
                            z.v[r*z.cs]!=frame.data[2][40*(v+r)+end])return 124;
#endif
    return 0;
}
int checkloop(void);
int checkloop(void)
{
    MpegEncContext *s=&decoder.c;
    XboxMvPlan z;
    for(int j=0;j<20480;j++)data[j]=(uint8_t)(j*73+19);
    const int d[6]={INT_MIN,INT_MIN+1,-100000,100000,INT_MAX-1,INT_MAX};
    int ret;
    for(int n=0;n<4;n++) {
        setup(n&1?63:64,n&1?49:48,n&2);
        for(int bx=0;bx<5;bx++)for(int by=0;by<4;by++)
            for(int dx=-96;dx<=96;dx++)for(int dy=-96;dy<=96;dy++)
                if((ret=address_check(bx,by,dx,dy)))return ret;
        for(int i=0;i<6;i++)for(int j=0;j<6;j++)
            if((ret=address_check(1,1,d[i],d[j])))return ret;
    }
#define NO(caseid,expr) do{setup(64,48,0);expr;if(plan(&z,1))return caseid;}while(0)
    NO(21,s->last_pic.ptr=0);NO(22,picture.f=0);NO(23,s->avctx->active_thread_type=1);
    NO(24,s->avctx->lowres=1);NO(25,s->mcsel=1);NO(26,s->quarter_sample=1);
    NO(27,s->obmc=1);NO(28,s->progressive_sequence=0);NO(29,s->mv_type=MV_TYPE_8X8);
    NO(30,s->mv_dir=MV_DIR_BACKWARD);NO(31,s->pict_type=AV_PICTURE_TYPE_B);
    NO(32,s->mb_x=INT_MIN);NO(33,s->mb_y=INT_MAX);NO(34,frame.width=INT_MAX);
    NO(35,frame.height=INT_MIN);NO(36,frame.format=AV_PIX_FMT_YUV444P);
    NO(37,frame.data[0]=0);NO(38,frame.buf[0]=0);NO(39,frame.linesize[0]=-80);
    NO(40,frame.linesize[0]=INT_MAX);NO(41,s->last_pic.data[0]++);
    NO(42,owner[0].size--);NO(43,owner[0].size=SIZE_MAX);
    NO(44,owner[0].data=data+33);NO(45,s->cur_pic.linesize[0]++);
    NO(46,s->last_pic.linesize[0]--);NO(47,owner[0].data=0);
    NO(48,s->width=32);NO(49,s->height=47);NO(50,s->mb_x=-1);
#if XBOX_MV_CHROMA
    NO(51,owner[1].size--);NO(52,owner[2].size--);NO(53,frame.linesize[2]--);
    NO(54,s->last_pic.data[1]=0);NO(55,frame.data[2]=0);
    NO(56,s->cur_pic.linesize[2]=INT_MAX);
    setup(64,48,1);owner[0].size--;if(plan(&z,1))return 57;
#endif
    setup(64,48,1);
    if(plan(&z,0))return 58;
#if TEST_FRAME
    decoder.decode_mb=mpeg4_decode_mb;
    if(xbox_mv_frame(&av,0,0,0)!=-19||decoder.decode_mb!=xbox_mv_plain)return 59;
    clearbytes(owner,sizeof owner);
    if(xbox_mv_first(&decoder)!=7||decoder.decode_mb!=xbox_mv_plain)return 60;
#endif
    return 19;
}
