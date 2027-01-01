// SPDX-License-Identifier: GPL-2.0-or-later
// Single-file replay for FFmpeg n9.1. Use the exact private headers from the
// host build. No deployment, downloaded video, GPU, presentation or audio.
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "config.h"
#include "libavcodec/avcodec.h"
#include "libavcodec/codec_internal.h"
#include "libavcodec/h264dec.h"
#include "libavcodec/mpeg4videodec.h"
#include "libavformat/avformat.h"
#include "libavutil/mem.h"
#include "libavutil/sha.h"

extern const FFCodec ff_mpeg4_decoder;
typedef void (*Raw)(void);
Raw original[512];
uint64_t hits[512], binds[512], identity[512], frac[512][64], pairs[512][512];
uint64_t heights[512][17], bad_phase, bad_height;
unsigned previous;
_Static_assert(sizeof(void*) == 8, "MinGW x64 only");
#include "hooks.h"

#define CHECK(x) do { if (!(x)) { fprintf(stderr, "Failed line %d, %s\n", __LINE__, #x); exit(2); } } while (0)
#define OK(x) CHECK((x) >= 0)
static int calls;
static int observe(AVCodecContext *c, AVFrame *frame, int flags)
{
    CHECK(!c->active_thread_type);
    install(c);
    ++calls;
    return avcodec_default_get_buffer2(c, frame, flags);
}

int main(int argc, char **argv)
{
    CHECK(argc == 5);
    const int count = atoi(argv[2]), meter = atoi(argv[3]), fast = atoi(argv[4]);
    CHECK(count > 0 && (meter == 0 || meter == 1) && (fast == 0 || fast == 1));
    AVFormatContext *fmt = NULL;
    AVPacket *pkt = av_packet_alloc();
    AVFrame *frame = av_frame_alloc();
    struct AVSHA *sha = av_sha_alloc();
    CHECK(pkt && frame && sha);
    OK(av_sha_init(sha, 256));
    OK(avformat_open_input(&fmt, argv[1], NULL, NULL));
    int track = av_find_best_stream(fmt, AVMEDIA_TYPE_VIDEO, -1, -1, NULL, 0);
    if (track < 0) {
        for (unsigned n = 0; n < fmt->nb_streams; ++n)
            if (fmt->streams[n]->codecpar->codec_type == AVMEDIA_TYPE_VIDEO) {
                track = n;
                break;
            }
    }
    CHECK(track >= 0);
    AVCodecParameters *par = fmt->streams[track]->codecpar;
    const AVCodec *codec = par->codec_id == AV_CODEC_ID_MPEG4
        ? &ff_mpeg4_decoder.p : avcodec_find_decoder(par->codec_id);
    CHECK(codec && (codec->id == AV_CODEC_ID_H264 || codec->id == AV_CODEC_ID_MPEG4));
    AVCodecContext *c = avcodec_alloc_context3(codec);
    CHECK(c);
    OK(avcodec_parameters_to_context(c, par));
    c->thread_count = 1;
    c->thread_type = 0;
    if (meter)
        c->get_buffer2 = observe;
    if (fast) {
        CHECK(codec->id == AV_CODEC_ID_H264);
        c->skip_loop_filter = AVDISCARD_ALL;
        c->flags2 |= AV_CODEC_FLAG2_FAST;
    }
    OK(avcodec_open2(c, codec, NULL));
    unsigned frames = 0, packets = 0, types[4] = {0};
    for (;;) {
        int eof = packets == (unsigned)count;
        if (!eof) {
            int r = av_read_frame(fmt, pkt);
            if (r == AVERROR_EOF)
                eof = 1;
            else {
                OK(r);
                if (pkt->stream_index != track) {
                    av_packet_unref(pkt);
                    continue;
                }
                ++packets;
            }
        }
        previous = 0; // No transitions across packet boundaries.
        OK(avcodec_send_packet(c, eof ? NULL : pkt));
        av_packet_unref(pkt);
        for (;;) {
            int r = avcodec_receive_frame(c, frame);
            if (r == AVERROR(EAGAIN) || r == AVERROR_EOF)
                break;
            OK(r);
            CHECK(frame->format == AV_PIX_FMT_YUV420P && !frame->decode_error_flags);
            CHECK(frame->pict_type >= 1 && frame->pict_type <= 3);
            types[frame->pict_type]++;
            for (int p = 0; p < 3; ++p) {
                int w = frame->width >> !!p, h = frame->height >> !!p;
                for (int y = 0; y < h; ++y)
                    av_sha_update(sha, frame->data[p] + y * frame->linesize[p], w);
            }
            av_frame_unref(frame);
            ++frames;
        }
        if (eof)
            break;
    }
    CHECK(frames == packets && frames > 0 && !bad_phase && !bad_height);
    CHECK(!meter || calls >= (int)frames);
    uint8_t digest[32];
    av_sha_final(sha, digest);
    printf("output,%s,%d,%d,%u,%u,%u,%u,%u,", codec->name, c->width, c->height,
           packets, frames, types[1], types[2], types[3]);
    for (int k = 0; k < 32; ++k)
        printf("%02x", digest[k]);
    puts("");
    av_free(sha);
    avcodec_free_context(&c);
    av_packet_free(&pkt);
    av_frame_free(&frame);
    avformat_close_input(&fmt);
    if (meter) {
        for (size_t i = 0; i < sizeof(labels)/sizeof(*labels); ++i) {
            if (!binds[i] && !hits[i])
                continue;
            printf("slot,%s,%" PRIu64 ",%" PRIu64 ",%" PRIu64 "\n", labels[i], hits[i], binds[i], identity[i]);
            for (int k = 0; k < 64; ++k)
                if (frac[i][k])
                    printf("chroma,%s,%d,%d,%" PRIu64 "\n", labels[i], k&7, k>>3, frac[i][k]);
            for (int h = 0; h < 17; ++h)
                if (heights[i][h])
                    printf("height,%s,%d,%" PRIu64 "\n", labels[i], h, heights[i][h]);
            for (size_t j = 1; j <= sizeof(labels)/sizeof(*labels); ++j)
                if (pairs[i][j])
                    printf("pair,%s,%s,%" PRIu64 "\n", labels[j-1], labels[i], pairs[i][j]);
        }
    }
    return 0;
}
