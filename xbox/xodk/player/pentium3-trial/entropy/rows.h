/*
 * SPDX-License-Identifier: LGPL-2.1-or-later
 * Motion vector rows contain four packed 16-bit (x,y) pairs. Copy bits
 * with the original SSE MOVAPS and SHUFPS instructions. No FP arithmetic.
 * The existing aligned AV_COPY128 API and FFmpeg's aligned macroblock
 * storage promise 16-byte alignment. Keep sub-block stores unchanged.
 */
#include "rectangle.h"
typedef float XbRow __attribute__((vector_size(16), may_alias));
static av_always_inline void xb_copy_row(void *dest, const void *source)
{
    *(XbRow *)dest = *(const XbRow *)source;
}

static av_always_inline void xb_clear_row(void *dest)
{
    *(XbRow *)dest = (XbRow){0};
}
static av_always_inline void xb_rectangle(void *p, int width, int height,
                                          int stride, uint32_t bits, int size)
{
    if (size == 4 && width == 4 && stride == 8 && (height == 2 || height == 4)) {
        float lane;
        __builtin_memcpy(&lane, &bits, 4);
        const XbRow row = {lane, lane, lane, lane};
        XbRow *out = p;
        out[0] = row;
        out[2] = row;
        if (height == 4) {
            out[4] = row;
            out[6] = row;
        }
        return;
    }
    fill_rectangle(p, width, height, stride, bits, size);
}

#undef AV_COPY128
#define AV_COPY128 xb_copy_row
#undef AV_ZERO128
#define AV_ZERO128 xb_clear_row
#define fill_rectangle xb_rectangle
