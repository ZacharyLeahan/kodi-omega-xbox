// SPDX-License-Identifier: LGPL-2.1-or-later
// Local measurement hook. The instrumented host decoder is single threaded.
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
int mv_active,mv_frame;
static FILE *mv_output;
static unsigned long long mv_counts[16];
static void mv_log(MpegEncContext *s,int dir) {
    if(!mv_active)return;
    mv_counts[0]++;
    if(s->mv_type!=MV_TYPE_16X16||dir!=0||s->pict_type!=AV_PICTURE_TYPE_P||
       s->mcsel||s->quarter_sample||s->obmc||!s->progressive_sequence||
       s->avctx->active_thread_type||s->avctx->lowres||!s->last_pic.ptr||
       !s->last_pic.ptr->f){mv_counts[1]++;return;}
    const AVFrame *f=s->last_pic.ptr->f;
    if(f->format!=AV_PIX_FMT_YUV420P||f->width!=s->width||f->height!=s->height){mv_counts[2]++;return;}
    for(int p=0;p<3;p++) {
        if(s->last_pic.data[p]!=f->data[p]||
            f->linesize[p]!=s->last_pic.linesize[p]||
            f->linesize[p]!=s->cur_pic.linesize[p]||f->linesize[p]<((f->width+(p!=0))>>(p!=0))||
            f->linesize[p]>32768||!f->data[p]){mv_counts[3]++;return;}
    }
    int mask=0;
    for(int i=0;i<6;i++)mask=2*mask+(s->block_last_index[i]>=0);
    int skipped=!!(s->cur_pic.mb_type[s->mb_x+s->mb_y*s->mb_stride]&MB_TYPE_SKIP);
    if(skipped)mv_counts[4]++;
    if(!mask)mv_counts[5]++;
    if(!mv_output){
        mv_output=fopen(getenv("MV_CAPTURE"),"wb");
        if(!mv_output)abort();
        int dims[4]={s->width,s->height,f->linesize[0],f->linesize[1]};
        if(fwrite(dims,sizeof dims,1,mv_output)!=1)abort();
    }
    int16_t r[6]={mv_frame,s->mb_x,s->mb_y,s->mv[0][0][0],s->mv[0][0][1],mask|(skipped<<6)};
    if(fwrite(r,sizeof r,1,mv_output)!=1)abort();
}
void mv_report(void) {
    if(mv_output&&fclose(mv_output))abort();
    fprintf(stderr,"mc rows,non16,format,plane,skip,nores");
    for(int n=0;n<6;n++)fprintf(stderr,",%llu",mv_counts[n]);
    fputc('\n',stderr);
}
