// SPDX-License-Identifier: GPL-2.0-or-later
// Single-thread path-level parity. Based on the Omega dispatch/replay.c harness.
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "libavformat/avformat.h"
#include "libavcodec/avcodec.h"
#include "libavutil/mem.h"
#include "libavutil/sha.h"

#define CHECK(ok) do { if (!(ok)) { fprintf(stderr, "failed at %d: %s\n", __LINE__, #ok); exit(1); } } while (0)
#define OK(expr) CHECK((expr) >= 0)
uint64_t pairs[2][64], total, emulated, small;

int main(int argc, char **argv)
{
    CHECK(argc == 4);
    int limit = atoi(argv[2]), fast = atoi(argv[3]);
    CHECK(limit > 0 && (fast == 0 || fast == 1));
    AVFormatContext *file = NULL;
    AVPacket *packet = av_packet_alloc();
    AVFrame *frame = av_frame_alloc();
    struct AVSHA *sha = av_sha_alloc();
    CHECK(packet && frame && sha);
    OK(av_sha_init(sha, 256));
    OK(avformat_open_input(&file, argv[1], NULL, NULL));
    int track = av_find_best_stream(file, AVMEDIA_TYPE_VIDEO, -1, -1, NULL, 0);
    CHECK(track >= 0);
    AVCodecParameters *params = file->streams[track]->codecpar;
    CHECK(params->codec_id == AV_CODEC_ID_H264);
    const AVCodec *codec = avcodec_find_decoder(params->codec_id);
    CHECK(codec);
    AVCodecContext *dec = avcodec_alloc_context3(codec);
    CHECK(dec);
    OK(avcodec_parameters_to_context(dec, params));
    dec->thread_count = 1;
    dec->thread_type = 0;
    if (fast) {
        dec->skip_loop_filter = AVDISCARD_ALL;
        dec->flags2 |= AV_CODEC_FLAG2_FAST;
    }
    OK(avcodec_open2(dec, codec, NULL));
    int sent = 0, received = 0;
    for (;;) {
        if (sent < limit) {
            OK(av_read_frame(file, packet));
            if (packet->stream_index != track) {
                av_packet_unref(packet);
                continue;
            }
            ++sent;
            OK(avcodec_send_packet(dec, packet));
            av_packet_unref(packet);
        } else {
            OK(avcodec_send_packet(dec, NULL));
        }
        for (;;) {
            int result = avcodec_receive_frame(dec, frame);
            if (result == AVERROR(EAGAIN))
                break;
            if (result == AVERROR_EOF)
                goto done;
            OK(result);
            CHECK(!dec->active_thread_type && frame->format == AV_PIX_FMT_YUV420P && !frame->decode_error_flags);
            for (int i = 0; i < 3; ++i) {
                int h = frame->height >> !!i, w = frame->width >> !!i;
                for (int y = 0; y < h; ++y)
                    av_sha_update(sha, frame->data[i] + frame->linesize[i]*y, w);
            }
            ++received;
            av_frame_unref(frame);
        }
    }
done:
    CHECK(sent == limit && received == limit);
    uint8_t digest[32];
    av_sha_final(sha, digest);
    printf("%d,", received);
    for (int i = 0; i < 32; ++i)
        printf("%02x", digest[i]);
    printf(",%" PRIu64 ",%" PRIu64 ",%" PRIu64, total, emulated, small);
    for (int op = 0; op < 2; ++op)
        for (int p = 0; p < 64; ++p)
            printf(",%" PRIu64, pairs[op][p]);
    puts("");
    av_free(sha);
    av_frame_free(&frame);
    av_packet_free(&packet);
    avcodec_free_context(&dec);
    avformat_close_input(&file);
    return 0;
}
