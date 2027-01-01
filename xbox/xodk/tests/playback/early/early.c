/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Early reference hints for FFmpeg n9.1. Address derivation follows
 * Michael Niedermayer and FFmpeg contributors' h264_mb.c and h264_mc_template.c.
 * The timing idea follows Han Chen, Princeton TR-675-03, chapter 3.
 * This diagnostic neither reads pixels nor changes reconstruction state.
 */
#include "h264dec.h"
#include "h264data.h"
#include "mpegutils.h"
#include "early.h"

#ifdef EARLY_AUDIT
extern void xb_audit(const uint8_t *address);
#define FETCH(p) xb_audit(p)
#else
#define FETCH(p) __builtin_prefetch((p), 0, 3)
#endif
#ifdef EARLY_STATS
unsigned long long xb_stats[16];
#define COUNT(i,n) (xb_stats[i]+=(n))
#else
#define COUNT(i,n) ((void)0)
#endif

/* 1,408 and 704 are exact multiples of 32. Unroll the constant-offset
 * hints, so no speculative pointer to a row beyond the rectangle is needed. */
static av_always_inline void four(const uint8_t *p, int stride)
{
    FETCH(p);
    FETCH(p + stride);
    FETCH(p + 2*stride);
    FETCH(p + 3*stride);
}
static av_always_inline void column(const uint8_t *p, int stride, int height)
{
    four(p,stride);
    if (height >= 8)
        four(p + 4*stride,stride);
    if (height == 16) {
        four(p + 8*stride,stride);
        four(p + 12*stride,stride);
    }
}
static av_always_inline void rect(const uint8_t *base, int pitch, int x, int y,
                                  int width, int height, int skip_first)
{
    /* Probe only samples inside the actual prediction rectangle. Once x and y
     * have passed the geometric checks, every pointer stays in a visible row.
     * The six-tap interpolation halo is deliberately omitted. */
    const uint8_t *p=base + y*pitch + x;
    if (!skip_first) {
        column(p,pitch,height);
        COUNT(6,height);
    } else {
        COUNT(7,height);
    }
    if ((x&31)+width > 32) {
        column(p+width-1,pitch,height);
        COUNT(6,height);
        COUNT(8,height);
    }
}

/* At most one left neighbor. A match is safe to omit even if it was evicted:
 * this is a hint, never an assumption that prediction bytes are available.
 * No state survives a slice, seek, decoder reset or worker hand-off. */
static av_always_inline unsigned previous(const H264Context *h,
                                         const H264SliceContext *sl,
                                         unsigned list, unsigned ref, int x, int y)
{
    const H264Picture *p=&h->cur_pic;
    if (sl->mb_x == 0 || h->mb_stride!=81 || h->b_stride!=320 ||
        sl->mb_xy != sl->mb_y * 81 + sl->mb_x ||
        !h->slice_table || !p->mb_type || !p->ref_index[list] || !p->motion_val[list])
        return 0;
    const int left=sl->mb_xy-1;
    if (h->slice_table[left]!=sl->slice_num) return 0;
    const unsigned type=p->mb_type[left];
    if (!IS_16X16(type) || IS_INTERLACED(type) || !IS_DIR(type,0,list) ||
        p->ref_index[list][4*left+1] != (int)ref)
        return 0;
    const int block=sl->mb_y*4*320+sl->mb_x*4-1;
    const int16_t *mv=p->motion_val[list][block];
    const int ax = (sl->mb_x - 1) * 16 + (mv[0] >> 2);
    const int ay = sl->mb_y * 16 + (mv[1] >> 2);
    if ((unsigned)ax > 1280-16 || (unsigned)ay > 720-16) return 0;
    const unsigned luma = ay==y && ((ax+15)>>5)==(x>>5);
    /* Floor to chroma coordinates before adding the 8-sample width.
     * For ax=49 the final central chroma sample is 31, not 32. */
    const unsigned chroma = (ay>>1)==(y>>1) && (((ax>>1)+7)>>5)==(x>>6);
    return luma | (chroma<<1);
}

void xb_early(const H264Context *h, const H264SliceContext *sl, unsigned type)
{
    const unsigned mode=p3_mask;
    COUNT(0,1);
    if (mode < 2 || mode > 5 || (mode==5 && IS_SKIP(type)) ||
        h->pixel_shift || !h->ps.sps || CHROMA(h)!=1 || !h->avctx ||
        h->avctx->active_thread_type || h->mb_width!=80 || h->mb_height!=45 ||
        sl->linesize!=1408 || sl->uvlinesize!=704 ||
        (unsigned)sl->mb_x >= 80 || (unsigned)sl->mb_y >= 45 ||
        sl->list_count-1u >= 2 || !IS_INTER(type) || IS_INTERLACED(type) ||
        FRAME_MBAFF(h) || MB_FIELD(sl) || FIELD_PICTURE(h))
        return;
    /* The first partition is enough to start useful traffic without waiting
     * for any residual bit. Small subpartitions use the ordinary demand path. */
    int width=16, height=16;
    if (!IS_16X16(type)) {
        if (IS_16X8(type)) height=8;
        else if (IS_8X16(type)) width=8;
        else if (IS_8X8(type) && IS_SUB_8X8(sl->sub_mb_type[0])) {
            width=height=8;
            type=sl->sub_mb_type[0];
        } else return;
    }
    const int full=(mode==3 || mode==4);
    const int k=scan8[0];
    for (unsigned list=0; list<sl->list_count; ++list) {
        if (!IS_DIR(type,0,list)) continue;
        COUNT(1,1);
        const unsigned n=sl->ref_cache[list][k];
        if (n >= 16 || n >= sl->ref_count[list] || sl->ref_count[list] > 16) continue;
        const H264Ref *r=&sl->ref_list[list][n];
        if ((r->reference & ~DELAYED_PIC_REF)!=PICT_FRAME ||
            !r->parent || r->parent->field_picture || r->parent->invalid_gap ||
            !r->data[0] || !r->data[1] || !r->data[2] ||
            (((uintptr_t)r->data[0]|(uintptr_t)r->data[1]|(uintptr_t)r->data[2])&31) ||
            r->linesize[0]!=1408 || r->linesize[1]!=704 || r->linesize[2]!=704)
            continue;
        const int x=sl->mb_x*16+(sl->mv_cache[list][k][0]>>2);
        const int y=sl->mb_y*16+(sl->mv_cache[list][k][1]>>2);
        if ((unsigned)x > 1280u-width || (unsigned)y > 720u-height) {
            COUNT(5,1);
            continue;
        }
        const unsigned drop = mode==4 ? previous(h,sl,list,n,x,y) : 0;
        COUNT(2+list,1);
        COUNT(4,1);
        rect(r->data[0],1408,x,y,width,full ? height : 8,drop & 1);
        if (full) {
            rect(r->data[1],704,x>>1,y>>1,width>>1,height>>1,drop & 2);
            rect(r->data[2],704,x>>1,y>>1,width>>1,height>>1,drop & 2);
        }
        p3_selected=mode;
    }
}
