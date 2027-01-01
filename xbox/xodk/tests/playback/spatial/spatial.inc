/*
 * SPDX-License-Identifier: LGPL-2.1-or-later
 * Derived from FFmpeg n9.1 libavcodec/h264_direct.c, h264_mvpred.h
 * by Michael Niedermayer and the FFmpeg contributors.
 * Narrow direct spatial B_SKIP path for frame-coded, single-worker H.264.
 */
#ifdef AVC_STATS
unsigned avc_stats[16];
#define AVC_HIT(i) (++avc_stats[i])
#else
#define AVC_HIT(i) ((void)0)
#endif

/* Return the two componentwise signed medians of two lists in four lanes.
 * PIII has MMXEXT PMINSW and PMAXSW. The scalar fallback is only a test option. */
static av_always_inline uint64_t avc_median(uint64_t a, uint64_t b, uint64_t c)
{
#ifdef AVC_SCALAR
    uint64_t out=0;
    for (int k=0; k<64; k+=16) {
        int x=(int16_t)(a>>k), y=(int16_t)(b>>k), z=(int16_t)(c>>k);
        out |= (uint64_t)(uint16_t)mid_pred(x,y,z)<<k;
    }
    return out;
#else
    uint64_t out;
    __asm__ volatile (
        "movq %1, %%mm0\n\t"
        "movq %2, %%mm1\n\t"
        "movq %%mm0, %%mm2\n\t"
        "pminsw %%mm1, %%mm0\n\t"
        "pmaxsw %%mm2, %%mm1\n\t"
        "pminsw %3, %%mm1\n\t"
        "pmaxsw %%mm1, %%mm0\n\t"
        "movq %%mm0, %0\n\t"
        "emms"
        : "=m"(out) : "m"(a), "m"(b), "m"(c)
        : "mm0","mm1","mm2");
    return out;
#endif
}

static av_always_inline uint64_t avc_vectors(const H264Picture *pic, int idx)
{
    return AV_RN32A(pic->motion_val[0][idx]) |
           ((uint64_t)AV_RN32A(pic->motion_val[1][idx])<<32);
}

static av_always_inline int avc_stationary(const int16_t v[2])
{
    return FFABS(v[0]) <= 1 && FFABS(v[1]) <= 1;
}

static av_always_inline void avc_splat(const H264Context *h, H264SliceContext *sl,
                                       int list, int xy, int block, uint32_t bits)
{
    float lane;
    __builtin_memcpy(&lane,&bits,sizeof(bits));
    const XbRow row={lane,lane,lane,lane};
    const int origin=scan8[0];
    int16_t (*dst)[2]=h->cur_pic.motion_val[list]+block;
    for (int y=0; y<4; ++y) {
        *(XbRow *)sl->mv_cache[list][origin+8*y]=row;
        *(XbRow *)dst[y*h->b_stride]=row;
        AV_WN32A(sl->ref_cache[list]+origin+8*y,0);
    }
    AV_WN32A(h->cur_pic.ref_index[list]+4*xy,0);
    AV_ZERO128(sl->mvd_table[list]+(FMO ? 8*xy : h->mb2br_xy[xy]));
}

static av_noinline int avc_spatial(const H264Context *h, H264SliceContext *sl)
{
    const int xy=sl->mb_xy;
    const int l=xy-1, t=xy-h->mb_stride;
    const H264Picture *p=&h->cur_pic;
    if (!sl->direct_spatial_mv_pred || FRAME_MBAFF(h) || FIELD_PICTURE(h) ||
        MB_FIELD(sl) || FMO || sl->list_count!=2 || h->avctx->active_thread_type ||
        sl->mb_x<=0 || sl->mb_y<=0 || h->slice_table[l]!=sl->slice_num ||
        h->slice_table[t]!=sl->slice_num)
        return 0;
    AVC_HIT(2);
    /* Both A and B contribute a valid reference zero in each reference list.
     * Therefore the selected references are both zero, and for each list the
     * standard always takes the median, regardless of C's reference index. */
    const int common=p->mb_type[l]&p->mb_type[t];
    if (!USES_LIST(common,0) || !USES_LIST(common,1)) return 0;
    AVC_HIT(3);
    if (p->ref_index[0][4*l+1] | p->ref_index[1][4*l+1] |
        p->ref_index[0][4*t+2] | p->ref_index[1][4*t+2]) return 0;
    AVC_HIT(4);
    const int block=h->mb2b_xy[xy];
    uint64_t mv=avc_vectors(p,block-1);
    const uint64_t top=avc_vectors(p,block-h->b_stride);
    if (mv!=top) {
        AVC_HIT(5);
        if (sl->mb_x+1>=h->mb_width || h->slice_table[t+1]!=sl->slice_num)
            return 0;
        const int type=p->mb_type[t+1];
        if (!type) return 0;
        const int tr=block-h->b_stride+4;
        const uint32_t c0=USES_LIST(type,0) ? AV_RN32A(p->motion_val[0][tr]) : 0;
        const uint32_t c1=USES_LIST(type,1) ? AV_RN32A(p->motion_val[1][tr]) : 0;
        mv=avc_median(mv,top,c0|((uint64_t)c1<<32));
    }
    int type=MB_TYPE_16x16 | MB_TYPE_DIRECT2 | MB_TYPE_SKIP | MB_TYPE_L0L1;
    if (!mv) {
        AVC_HIT(6);
        type &= ~(MB_TYPE_P1L0|MB_TYPE_P1L1);
    } else {
        AVC_HIT(7);
        const H264Picture *col=sl->ref_list[1][0].parent;
        if (!col || col->field_picture) return 0;
        const int ct=col->mb_type[xy];
        if (IS_INTERLACED(ct) || !(ct & (MB_TYPE_16x16|MB_TYPE_INTRA4x4|
                                           MB_TYPE_INTRA16x16|MB_TYPE_INTRA_PCM)))
            return 0;
        if (!IS_INTRA(ct) && !col->long_ref) {
            const int r=col->ref_index[0][4*xy];
            if ((r==0 && avc_stationary(col->motion_val[0][block])) ||
                (r<0 && col->ref_index[1][4*xy]==0 && h->x264_build>33U &&
                 avc_stationary(col->motion_val[1][block]))) {
                AVC_HIT(8);
                mv=0;
            }
        }
    }
#ifdef AVC_SHADOW
    /* Compare the standard direct predictor and writeback on every hit. */
    int reference=MB_TYPE_L0L1 | MB_TYPE_DIRECT2 | MB_TYPE_SKIP;
    fill_decode_neighbors(h,sl,reference);
    fill_decode_caches(h,sl,reference);
    ff_h264_pred_direct_motion(h,sl,&reference);
    reference |= MB_TYPE_SKIP;
    write_back_motion(h,sl,reference);
    av_assert0(type==reference);
    for (int list=0;list<2;++list) {
        uint32_t bits=(uint32_t)(mv>>(list*32));
        av_assert0(AV_RN32A(p->ref_index[list]+4*xy)==0);
        for (int y=0;y<4;y++)for (int x=0;x<4;x++) {
            av_assert0(!sl->ref_cache[list][scan8[0]+8*y+x]);
            av_assert0(AV_RN32A(sl->mv_cache[list][scan8[0]+8*y+x])==bits);
            av_assert0(AV_RN32A(p->motion_val[list][block+y*h->b_stride+x])==bits);
        }
    }
#endif
    avc_splat(h,sl,0,xy,block,(uint32_t)mv);
    avc_splat(h,sl,1,xy,block,(uint32_t)(mv>>32));
    AVC_HIT(9);
    return type;
}
