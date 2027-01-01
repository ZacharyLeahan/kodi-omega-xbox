// SPDX-License-Identifier: LGPL-2.1-or-later
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <inttypes.h>
#include <string.h>
#include "libavformat/avformat.h"
#include "libavutil/sha.h"
#include "libavutil/mem.h"

typedef struct IO {
    FILE *file;
    int64_t length, total, position;
    unsigned reads, largest, seeks, cap, packets;
    int64_t lastVideo;
} IO;

static int read_packet(void *v, uint8_t *buf, int size) {
    IO *s=v;
    int n=fread(buf,1,s->cap && size>s->cap?s->cap:size,s->file);
    if(n<=0) return feof(s->file)?AVERROR_EOF:AVERROR(EIO);
    printf("%u,%lld,%lld,%d,%d\n",s->packets,(long long)s->lastVideo,(long long)s->position,size,n);
    s->position+=n;
    s->total+=n;
    s->reads++;
    if(n>s->largest) s->largest=n;
    return n;
}

static int64_t seek_file(void *v, int64_t offset, int whence) {
    IO *s=v;
    if(whence==AVSEEK_SIZE) return s->length;
    if(fseeko(s->file,offset,whence&~AVSEEK_FORCE))return AVERROR(EIO);
    s->seeks++;
    return s->position=ftello(s->file);
}
int main(int argc,char **argv) {
    if(argc<2) return 2;
    IO s={0};
    s.file=fopen(argv[1],"rb");
    s.cap=argc>2?atoi(argv[2]):0;
    int64_t seek=argc>3?atoll(argv[3]):0;
    if(!s.file || fseeko(s.file,0,SEEK_END))return 3;
    s.length=ftello(s.file);
    rewind(s.file);
    AVFormatContext *ctx=avformat_alloc_context();
    AVPacket *pkt=av_packet_alloc();
    struct AVSHA *sha=av_sha_alloc();
    av_sha_init(sha,256);
    AVIOContext *io=avio_alloc_context(av_malloc(65536),65536,0,&s,read_packet,NULL,seek_file);
    ctx->pb=io;
    ctx->flags|=AVFMT_FLAG_CUSTOM_IO;
    av_log_set_level(AV_LOG_VERBOSE);
    printf("packets,last_video_us,offset,requested,delivered\n");
    // XODK disables file protocol; explicit unregistered scheme emulates this in host builds.
    int result=avformat_open_input(&ctx,"omega://source",NULL,NULL);
    if(result!=0)return 4;
    int vi=av_find_best_stream(ctx,AVMEDIA_TYPE_VIDEO,-1,-1,NULL,0);
    if(vi<0)return 5;
    if(seek>0 && av_seek_frame(ctx,-1,seek*1000,AVSEEK_FLAG_BACKWARD)<0)return 6;
    unsigned videos=0;
    while((result=av_read_frame(ctx,pkt))>=0) {
        int64_t hdr[]={pkt->stream_index,pkt->pos,pkt->pts,pkt->dts,pkt->size,pkt->duration,pkt->flags};
        av_sha_update(sha,(uint8_t*)hdr,sizeof(hdr));
        av_sha_update(sha,pkt->data,pkt->size);
        if(pkt->stream_index==vi) {
            s.lastVideo=av_rescale_q(pkt->pts,ctx->streams[vi]->time_base,AV_TIME_BASE_Q);
            videos++;
        }
        s.packets++;
        av_packet_unref(pkt);
    }
    if(result!=AVERROR_EOF)return 7;
    unsigned char digest[32];
    av_sha_final(sha,digest);
    fprintf(stderr,"packets=%u videos=%u reads=%u largest=%u bytes=%lld seeks=%u buffer=%d sha=",s.packets,videos,s.reads,s.largest,(long long)s.total,s.seeks,io->buffer_size);
    for(int i=0;i<32;i++)fprintf(stderr,"%02x",digest[i]);
    fputc('\n',stderr);
    av_free(sha);
    av_packet_free(&pkt);
    avformat_close_input(&ctx);
    av_freep(&io->buffer);
    avio_context_free(&io);
    fclose(s.file);
    return 0;
}
