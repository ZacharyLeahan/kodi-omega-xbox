// SPDX-License-Identifier: LGPL-2.1-or-later
// 8-bit H.264 weighted prediction for Intel Pentium III. The formulas are
// those in FFmpeg n9.1 h264dsp_template.c. The wider depths and widths 2/4 use
// that template unchanged. Constants remain live for the whole block.
#ifndef XBOX_WEIGHT_H
#define XBOX_WEIGHT_H

#include <stddef.h>
#include <stdint.h>

#define XB_MMX_CLOBBERS "memory", "cc", "mm0", "mm1", "mm2", "mm3", "mm4", "mm5", "mm6", "mm7"
#define XB_MMX_SPLAT(v, reg) \
    "movd %[" #v "], %%" #reg "\n\t" \
    "pshufw $0, %%" #reg ", %%" #reg "\n\t"

#define XB_MMX_ROW_HEAD "1:\n\t"
#define XB_MMX_ROW_TAIL \
    "add %[stride], %[dst]\n\t" \
    "dec %[h]\n\t" \
    "jnz 1b\n\t" \
    "emms"

#define XB_MMX_ROW_2D \
    "add %[stride], %[src]\n\t" XB_MMX_ROW_TAIL

// Shift at most 7. A signed word saturating during bias addition is
// already outside the eventual [0,255] range, so signed saturation is exact.
#define XB_UNI_BODY(off) \
    "movq " #off "(%[dst]), %%mm0\n\t" \
    "movq %%mm0, %%mm1\n\t" \
    "punpcklbw %%mm7, %%mm0\n\t" \
    "punpckhbw %%mm7, %%mm1\n\t" \
    "pmullw %%mm6, %%mm0\n\t" \
    "pmullw %%mm6, %%mm1\n\t" \
    "paddsw %%mm5, %%mm0\n\t" \
    "paddsw %%mm5, %%mm1\n\t" \
    "psraw %%mm4, %%mm0\n\t" \
    "psraw %%mm4, %%mm1\n\t" \
    "packuswb %%mm1, %%mm0\n\t" \
    "movq %%mm0, " #off "(%[dst])\n\t"
#define XB_UNI_BLOCK(body) \
    __asm__ volatile( \
        XB_MMX_SPLAT(mul, mm6) XB_MMX_SPLAT(bias, mm5) \
        "movd %[shift], %%mm4\n\tpxor %%mm7, %%mm7\n\t" \
        XB_MMX_ROW_HEAD body XB_MMX_ROW_TAIL \
        : [dst]"+&r"(dst), [h]"+&r"(height) \
        : [stride]"r"(stride), [mul]"rm"(weight), [bias]"rm"(bias), [shift]"rm"(shift) \
        : XB_MMX_CLOBBERS)

static inline __attribute__((always_inline)) void
xbox_uni(uint8_t *dst, ptrdiff_t stride, int width, int height,
         int shift, int weight, int offset)
{
    const int bias = offset * (1 << shift) + ((1 << shift) >> 1);
    if (weight == (1 << shift) && offset == 0)
        return;
    if (width == 16)
        XB_UNI_BLOCK(XB_UNI_BODY(0) XB_UNI_BODY(8));
    else
        XB_UNI_BLOCK(XB_UNI_BODY(0));
}

// For weights 3:1 and 1:3, floor((3*a+b+2)/4) equals
// ceil((a+floor((a+b)/2))/2). The complement of PAVGB on the
// complements supplies the inner floor exactly, even for odd sums.
#define XB_QUARTER(off, a, b) \
    "movq " #off "(%[" #a "]), %%mm0\n\t" \
    "movq " #off "(%[" #b "]), %%mm1\n\t" \
    "movq %%mm0, %%mm2\n\t" \
    "pxor %%mm7, %%mm1\n\t" \
    "pxor %%mm7, %%mm2\n\t" \
    "pavgb %%mm1, %%mm2\n\t" \
    "pxor %%mm7, %%mm2\n\t" \
    "pavgb %%mm2, %%mm0\n\t" \
    "movq %%mm0, " #off "(%[dst])\n\t"

#define XB_QUARTER_LOOP(body) \
    __asm__ volatile("pcmpeqb %%mm7, %%mm7\n\t" XB_MMX_ROW_HEAD body XB_MMX_ROW_2D \
        : [dst]"+&r"(dst), [src]"+&r"(src), [h]"+&r"(height) \
        : [stride]"r"(stride) : XB_MMX_CLOBBERS)
#define XB_QUARTER_BLOCK(a,b) \
    do { if (width == 16) XB_QUARTER_LOOP(XB_QUARTER(0,a,b) XB_QUARTER(8,a,b)); \
         else XB_QUARTER_LOOP(XB_QUARTER(0,a,b)); } while (0)

// Implicit bipred weights sum to 64. Reformulate the result as
// dst + floor(((src-dst)*weight_src + 32)/64). With |weight_src|<=128
// the largest magnitude of the intermediate is 255*128+32 = 32672.
#define XB_IMPLICIT(off) \
    "movq " #off "(%[dst]), %%mm0\n\t" \
    "movq " #off "(%[src]), %%mm2\n\t" \
    "movq %%mm0, %%mm1\n\tmovq %%mm2, %%mm3\n\t" \
    "punpcklbw %%mm7, %%mm0\n\tpunpcklbw %%mm7, %%mm2\n\t" \
    "punpckhbw %%mm7, %%mm1\n\tpunpckhbw %%mm7, %%mm3\n\t" \
    "psubw %%mm0, %%mm2\n\tpsubw %%mm1, %%mm3\n\t" \
    "pmullw %%mm6, %%mm2\n\tpmullw %%mm6, %%mm3\n\t" \
    "paddw %%mm5, %%mm2\n\tpaddw %%mm5, %%mm3\n\t" \
    "psraw $6, %%mm2\n\tpsraw $6, %%mm3\n\t" \
    "paddw %%mm2, %%mm0\n\tpaddw %%mm3, %%mm1\n\t" \
    "packuswb %%mm1, %%mm0\n\t" \
    "movq %%mm0, " #off "(%[dst])\n\t"

#define XB_IMPLICIT_LOOP(body) \
    __asm__ volatile(XB_MMX_SPLAT(ws, mm6) \
        "pcmpeqw %%mm5, %%mm5\n\tpsrlw $15, %%mm5\n\tpsllw $5, %%mm5\n\t" \
        "pxor %%mm7, %%mm7\n\t" XB_MMX_ROW_HEAD body XB_MMX_ROW_2D \
        : [dst]"+&r"(dst), [src]"+&r"(src), [h]"+&r"(height) \
        : [stride]"r"(stride), [ws]"rm"(ws) : XB_MMX_CLOBBERS)

// Arbitrary explicit weights use exact 32-bit paired multiply-adds. Both
// products and the signed bias can contribute more than one signed word.
#define XB_EXPLICIT(off) \
    "movq " #off "(%[dst]), %%mm0\n\t" \
    "movq " #off "(%[src]), %%mm1\n\t" \
    "movq %%mm0, %%mm2\n\t" \
    "punpcklbw %%mm1, %%mm0\n\tpunpckhbw %%mm1, %%mm2\n\t" \
    "movq %%mm0, %%mm1\n\tmovq %%mm2, %%mm3\n\t" \
    "punpcklbw %%mm7, %%mm0\n\tpunpckhbw %%mm7, %%mm1\n\t" \
    "punpcklbw %%mm7, %%mm2\n\tpunpckhbw %%mm7, %%mm3\n\t" \
    "pmaddwd %%mm6, %%mm0\n\tpmaddwd %%mm6, %%mm1\n\t" \
    "pmaddwd %%mm6, %%mm2\n\tpmaddwd %%mm6, %%mm3\n\t" \
    "paddd %%mm5, %%mm0\n\tpaddd %%mm5, %%mm1\n\t" \
    "paddd %%mm5, %%mm2\n\tpaddd %%mm5, %%mm3\n\t" \
    "psrad %%mm4, %%mm0\n\tpsrad %%mm4, %%mm1\n\t" \
    "psrad %%mm4, %%mm2\n\tpsrad %%mm4, %%mm3\n\t" \
    "packssdw %%mm1, %%mm0\n\tpackssdw %%mm3, %%mm2\n\t" \
    "packuswb %%mm2, %%mm0\n\t" \
    "movq %%mm0, " #off "(%[dst])\n\t"

#define XB_EXPLICIT_LOOP(body) \
    __asm__ volatile( \
        "movd %[mul], %%mm6\n\tpunpckldq %%mm6, %%mm6\n\t" \
        "movd %[bias], %%mm5\n\tpunpckldq %%mm5, %%mm5\n\t" \
        "movd %[shift], %%mm4\n\tpxor %%mm7, %%mm7\n\t" \
        XB_MMX_ROW_HEAD body XB_MMX_ROW_2D \
        : [dst]"+&r"(dst), [src]"+&r"(src), [h]"+&r"(height) \
        : [stride]"r"(stride), [mul]"rm"(mul), [bias]"rm"(bias), [shift]"rm"(shift) \
        : XB_MMX_CLOBBERS)

static inline __attribute__((always_inline)) void
xbox_bi(uint8_t *dst, const uint8_t *src, ptrdiff_t stride, int width, int height,
        int denom, int wd, int ws, int offset)
{
    if (denom == 5 && !offset && wd + ws == 64) {
        if (ws == 16) {
            XB_QUARTER_BLOCK(dst, src);
        } else if (ws == 48) {
            XB_QUARTER_BLOCK(src, dst);
        } else if (width == 16) {
            XB_IMPLICIT_LOOP(XB_IMPLICIT(0) XB_IMPLICIT(8));
        } else {
            XB_IMPLICIT_LOOP(XB_IMPLICIT(0));
        }
    } else {
        const uint32_t mul = (uint16_t)wd | ((uint32_t)ws << 16);
        const int bias = ((offset + 1) | 1) * (1 << denom);
        const int shift = denom + 1;
        if (width == 16)
            XB_EXPLICIT_LOOP(XB_EXPLICIT(0) XB_EXPLICIT(8));
        else
            XB_EXPLICIT_LOOP(XB_EXPLICIT(0));
    }
}
#endif
