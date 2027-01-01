/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Optional early references for FFmpeg's nonpartitioned MPEG-4 P path.
 * Placement inspired by Han Chen, MPEG Video Delivery on Tiled Displays,
 * ch. 3.4.2. Geometry follows FFmpeg mpegvideo_motion.c, H.263 16x16,
 * progressive YUV420P. No persistent pointers, loads, stores or waits.
 */
typedef struct XboxMvPlan {
    const uint8_t *y;
    int ys;
#if XBOX_MV_CHROMA
    const uint8_t *u, *v;
    int cs;
#endif
} XboxMvPlan;

/* Require an unmodified AVFrame view and a live, positive-pitch allocation.
 * Accept FFmpeg's independent planes and a single Xbox AVBufferRef.
 * Check a full visible plane in the owning buffer before pointer arithmetic.
 * Dimensions <=8192 and pitches <=32768 bound all products on 32-bit x86. */
static av_always_inline int xbox_mv_plane(const MpegEncContext *s, const AVFrame *f,
                                          int p, int w, int h, int stride)
{
    const AVBufferRef *b = f->buf[p] ? f->buf[p] : f->buf[0];
    const uintptr_t addr = (uintptr_t)f->data[p];
    if (!b || !b->data || !addr || f->data[p] != s->last_pic.data[p] ||
        stride < w || stride > 32768 || stride != s->last_pic.linesize[p] ||
        stride != s->cur_pic.linesize[p])
        return 0;
    const uintptr_t base = (uintptr_t)b->data;
    const size_t span = (size_t)(h - 1) * stride + w;
    return addr >= base && b->size <= UINTPTR_MAX - base && span <= b->size &&
           addr - base <= b->size - span;
}

static av_always_inline int xbox_mv_plan(XboxMvPlan *o, const MpegEncContext *s, int cbp)
{
    if (!cbp || s->pict_type != AV_PICTURE_TYPE_P ||
        s->mv_type != MV_TYPE_16X16 || s->mv_dir != MV_DIR_FORWARD ||
        !s->progressive_sequence || s->quarter_sample || s->obmc || s->mcsel ||
        s->avctx->lowres || s->avctx->active_thread_type ||
        !s->last_pic.ptr || !s->last_pic.ptr->f ||
        (unsigned)s->mb_x >= 512U || (unsigned)s->mb_y >= 512U)
        return 0;
    const AVFrame *f = s->last_pic.ptr->f;
    const int w = f->width, h = f->height;
    if (f->format != AV_PIX_FMT_YUV420P || w < 16 || w > 8192 || h < 16 ||
        h > 8192 || w != s->width || h != s->height)
        return 0;
    const int mx = s->mv[0][0][0], my = s->mv[0][0][1];
    const int x = 16 * s->mb_x + (mx >> 1), y = 16 * s->mb_y + (my >> 1);
    const int right = x + 15 + (mx & 1);
    if (x < 0 || y < 0 || right >= w || y + 15 + (my & 1) >= h)
        return 0;
    const int ys = f->linesize[0];
    if (!xbox_mv_plane(s, f, 0, w, h, ys))
        return 0;
#if XBOX_MV_CHROMA
    const int cw = (w + 1) >> 1, ch = (h + 1) >> 1;
    const int cright = (x >> 1) + 7 + !!(mx & 3);
    const int cs = f->linesize[1];
    if (cright >= cw || (y >> 1) + 7 + !!(my & 3) >= ch ||
        f->linesize[2] != cs ||
        !xbox_mv_plane(s, f, 1, cw, ch, cs) ||
        !xbox_mv_plane(s, f, 2, cw, ch, cs))
        return 0;
    o->cs = cs;
    o->u = f->data[1] + ((y >> 1) * cs + cright);
    o->v = f->data[2] + ((y >> 1) * cs + cright);
#endif
    o->ys = ys;
    o->y = f->data[0] + (y * ys + right);
    return 1;
}
#ifndef XBOX_MV_HINT
#define XBOX_MV_HINT(ptr) __builtin_prefetch((ptr), 0, 3)
#endif
static av_always_inline void xbox_mv_four(const uint8_t *base, int step)
{
    XBOX_MV_HINT(base);
#if !XBOX_MV_THIN
    XBOX_MV_HINT(base + step);
#endif
    XBOX_MV_HINT(base + 2 * step);
#if !XBOX_MV_THIN
    XBOX_MV_HINT(base + 3 * step);
#endif
}
static av_always_inline void xbox_mv_eight(const uint8_t *base, int step)
{
    xbox_mv_four(base, step);
    xbox_mv_four(base + 4 * step, step);
}
