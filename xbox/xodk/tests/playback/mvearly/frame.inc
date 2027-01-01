/* SPDX-License-Identifier: LGPL-2.1-or-later
 * h263dec.c performs one frame_start before any software decode_mb calls.
 * The AVFrame remains referenced for this decoding interval. Keep no cached
 * addresses or flags in a global, alter no struct and reset on every return.
 */
static int mpeg4_decode_mb(H263DecContext *const h);

/* Only the successful validator installs mpeg4_decode_mb directly. */
static int xbox_mv_plain(H263DecContext *h)
{
    return mpeg4_decode_mb(h);
}

static int xbox_mv_first(H263DecContext *h)
{
    const MpegEncContext *s = &h->c;
    int ok = s->pict_type == AV_PICTURE_TYPE_P && s->progressive_sequence &&
             !s->obmc && !s->quarter_sample && !s->avctx->lowres &&
             !s->avctx->active_thread_type && s->last_pic.ptr && s->last_pic.ptr->f;
    if (ok) {
        const AVFrame *f = s->last_pic.ptr->f;
        const int w = f->width, hgt = f->height;
        ok = f->format == AV_PIX_FMT_YUV420P && w >= 16 && w <= 8192 &&
             hgt >= 16 && hgt <= 8192 && w == s->width && hgt == s->height &&
             xbox_mv_plane(s, f, 0, w, hgt, f->linesize[0]);
#if XBOX_MV_CHROMA
        if (ok) {
            const int cw = (w + 1) >> 1, ch = (hgt + 1) >> 1;
            ok = f->linesize[1] == f->linesize[2] &&
                 xbox_mv_plane(s, f, 1, cw, ch, f->linesize[1]) &&
                 xbox_mv_plane(s, f, 2, cw, ch, f->linesize[2]);
        }
#endif
    }
    h->decode_mb = ok ? mpeg4_decode_mb : xbox_mv_plain;
    return mpeg4_decode_mb(h);
}

static int xbox_mv_frame(AVCodecContext *avctx, AVFrame *frame,
                         int *got_frame, AVPacket *packet)
{
    H263DecContext *const h = avctx->priv_data;
    if (h->decode_mb == mpeg4_decode_mb)
        h->decode_mb = xbox_mv_plain;
    const int ret = ff_h263_decode_frame(avctx, frame, got_frame, packet);
    if (h->decode_mb == mpeg4_decode_mb)
        h->decode_mb = xbox_mv_plain;
    return ret;
}

static av_always_inline int xbox_mv_plan(XboxMvPlan *o, const MpegEncContext *s, int cbp)
{
    if (!cbp || s->mv_type != MV_TYPE_16X16 || s->mv_dir != MV_DIR_FORWARD ||
        s->mcsel || (unsigned)s->mb_x >= 512U || (unsigned)s->mb_y >= 512U)
        return 0;
    const int mx = s->mv[0][0][0], my = s->mv[0][0][1];
    const int x = 16 * s->mb_x + (mx >> 1), y = 16 * s->mb_y + (my >> 1);
    const int right = x + 15 + (mx & 1);
    if (x < 0 || y < 0 || right >= s->width || y + 15 + (my & 1) >= s->height)
        return 0;
#if XBOX_MV_CHROMA
    const int cright = (x >> 1) + 7 + !!(mx & 3);
    if (cright >= ((s->width + 1) >> 1) ||
        (y >> 1) + 7 + !!(my & 3) >= ((s->height + 1) >> 1))
        return 0;
    const int cs = s->last_pic.linesize[1];
    o->cs = cs;
    o->u = s->last_pic.data[1] + ((y >> 1) * cs + cright);
    o->v = s->last_pic.data[2] + ((y >> 1) * cs + cright);
#endif
    const int ys = s->last_pic.linesize[0];
    o->ys = ys;
    o->y = s->last_pic.data[0] + (y * ys + right);
    return 1;
}
