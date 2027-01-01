# SPDX-License-Identifier: LGPL-2.1-or-later
from pathlib import Path


def fast_cache(src, seven):
    header=(src/'h264_mvpred.h').read_text()
    i=header.index('static void fill_decode_caches(')
    j=header.index('/**\n * decodes a P_SKIP',i)
    fn=header[i:j]
    fn=fn.replace('static void fill_decode_caches(','static av_always_inline void xb_fill_decode_caches(').replace('int mb_type)\n{','int mb_type, const int simple)\n{')
    fn=fn.replace('const uint8_t *left_block = sl->left_block;', '''// Non-MBAFF frames use FFmpeg's left_block_options[0] throughout.
    static const uint8_t ordinary_left[16] = {0,1,2,3,7,10,8,11,3,7,11,15,17,33,21,37};
    const uint8_t *left_block = simple ? ordinary_left : sl->left_block;''')
    fn=fn.replace('left_xy[LBOT]   = sl->left_mb_xy[LBOT];','left_xy[LBOT]   = simple ? left_xy[LTOP] : sl->left_mb_xy[LBOT];')
    fn=fn.replace('left_type[LBOT] = sl->left_type[LBOT];','left_type[LBOT] = simple ? left_type[LTOP] : sl->left_type[LBOT];')
    fn=fn.replace('IS_INTRA(mb_type)','(!simple && IS_INTRA(mb_type))')
    fn=fn.replace('FRAME_MBAFF(h)','(!simple && FRAME_MBAFF(h))')
    fn=fn.replace('CHROMA444(h)','(!simple && CHROMA444(h))').replace('CHROMA422(h)','(!simple && CHROMA422(h))')
    fn=fn.replace('!h->chroma_y_shift','!simple && !h->chroma_y_shift')
    fn=fn.replace('sl->topleft_partition &', '(simple ? -1 : sl->topleft_partition) &')
    fn=fn.replace('if (sl->slice_type_nos == AV_PICTURE_TYPE_B) {','''// The direct cache is shared by both reference lists.
                    if (sl->slice_type_nos == AV_PICTURE_TYPE_B &&
                        (!simple || list == 0 || !USES_LIST(mb_type, 0))) {''')
    fn+='''
static av_noinline void xb_generic(const H264Context *h, H264SliceContext *sl, int type)
{
    xb_fill_decode_caches(h, sl, type, 0);
}

static av_noinline void xb_inter420(const H264Context *h, H264SliceContext *sl, int type)
{
    xb_fill_decode_caches(h, sl, type, 1);
}

static av_always_inline void fill_decode_caches(const H264Context *h, H264SliceContext *sl,
                                                int type)
{
    if (!IS_INTRA(type) && !FRAME_MBAFF(h) && CHROMA(h) == 1 && h->chroma_y_shift)
        xb_inter420(h, sl, type);
    else
        xb_generic(h, sl, type);
}

'''
    Path('mvfast.h').write_text(header[:i]+fn+header[j:])
    return seven.replace('#include "h264_mvpred.h"', '#include "rows.h"\n#include "mvfast.h"')
