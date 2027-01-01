// SPDX-License-Identifier: LGPL-2.1-or-later
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include "libavformat/avformat.h"
#include "libavcodec/codec_internal.h"
#include "libavcodec/avcodec.h"
#include "libavutil/sha.h"
#include "libavutil/mem.h"
#include "libavutil/adler32.h"
#include "libavutil/cpu.h"
extern const FFCodec ff_mpeg4_decoder;

static AVFrame *frame;
static AVCodecContext *decoder;
static AVStream *stream;
static int64_t start,limit;
static unsigned frames,decoded;
static struct AVSHA *sha;
#ifdef STATS
extern uint64_t count[2048];
#endif

static int receive(void) {
    int rc;
    while((rc=avcodec_receive_frame(decoder,frame))>=0) {
        decoded++;
        if(frame->format!=AV_PIX_FMT_YUV420P)return -1;
        int64_t pts=av_rescale_q(frame->best_effort_timestamp,stream->time_base,AV_TIME_BASE_Q);
        if(pts>=limit)return 1;
        if(pts>=start) {
            frames++;
            uint32_t hash=1;
            for(int p=0;p<3;p++) {
                int h=frame->height>>(!!p),w=frame->width>>(!!p);
                for(int j=0;j<h;j++) {
                    const uint8_t *row=frame->data[p]+j*frame->linesize[p];
                    hash=av_adler32_update(hash,row,w);
                    if(sha)av_sha_update(sha,row,w);
                }
            }
            printf("%lld,%d,%u\n",(long long)pts,(int)frame->pict_type,hash);
        }
        av_frame_unref(frame);
    }
    return (rc==AVERROR(EAGAIN)||rc==AVERROR_EOF)?0:-1;
}
int main(int argc,char **argv) {
    if(argc<4)return 1;
    av_force_cpu_flags(0);
    AVFormatContext *ctx=NULL;
    if(avformat_open_input(&ctx,argv[1],NULL,NULL)<0)return 2;
    int vi=av_find_best_stream(ctx,AVMEDIA_TYPE_VIDEO,-1,-1,NULL,0);
    if(vi<0)return 3;
    stream=ctx->streams[vi];
    decoder=avcodec_alloc_context3(&ff_mpeg4_decoder.p);
    if(avcodec_parameters_to_context(decoder,stream->codecpar)<0 || avcodec_open2(decoder,&ff_mpeg4_decoder.p,NULL)<0)return 4;
#ifdef OMEGA_CHECK_VLC
    extern int omega_check_vlc(void);
    const int result=omega_check_vlc();
    if(result<0){fprintf(stderr,"VLC codebook mismatch %d\n",result);return 10;}
#endif
    frame=av_frame_alloc();
    AVPacket *pkt=av_packet_alloc();
    start=atoll(argv[2])*1000;
    limit=atoll(argv[3])*1000+start;
    if(argc>4){sha=av_sha_alloc();av_sha_init(sha,256);}
    if(start && av_seek_frame(ctx,vi,av_rescale_q(start,AV_TIME_BASE_Q,stream->time_base),AVSEEK_FLAG_BACKWARD)<0)return 5;
    int rc=0;
    while(!rc) {
        const int input=av_read_frame(ctx,pkt);
        if(input<0&&input!=AVERROR_EOF)return 6;
        if(input==AVERROR_EOF || pkt->stream_index==vi) {
            if(avcodec_send_packet(decoder,input==AVERROR_EOF?NULL:pkt)<0)return 7;
            if((rc=receive())<0)return 8;
        }
        if(input==AVERROR_EOF)break;
        av_packet_unref(pkt);
    }
    fprintf(stderr,"decoded=%u frames=%u profile=%d dims=%dx%d",decoded,frames,decoder->profile,decoder->width,decoder->height);
    if(sha) {
        uint8_t digest[32];av_sha_final(sha,digest);
        fprintf(stderr," sha=");
        for(int i=0;i<32;i++)fprintf(stderr,"%02x",digest[i]);
        av_free(sha);
    }
    fputc('\n',stderr);
#ifdef STATS
    for(int i=0;i<2048;i++)if(count[i])fprintf(stderr,"%d,%llu\n",i,(unsigned long long)count[i]);
#endif
    av_packet_free(&pkt);
    av_frame_free(&frame);
    avcodec_free_context(&decoder);
    avformat_close_input(&ctx);
    return frames==0?9:0;
}
