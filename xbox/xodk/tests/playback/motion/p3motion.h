/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Experimental PIII motion functions for FFmpeg n9.1 hpeldsp_init.c.
 * Eight-byte and sixteen-byte copies touch exactly one row at a time.
 * Use SSE1 moves only. No MMX/x87 transition required for a pure copy. */
static void p3_put16(uint8_t *d, const uint8_t *s, ptrdiff_t stride, int h)
{
    /* MOVUPS handles unaligned motion vectors. Do not bypass L1 on output:
       the residual adder almost always reads this same destination next. */
    for (; h >= 2; h -= 2) {
        __asm__ volatile("movups (%0), %%xmm0\n\t"
                         "movups (%0,%2), %%xmm1\n\t"
                         "movups %%xmm0, (%1)\n\t"
                         "movups %%xmm1, (%1,%2)"
                         : : "r"(s), "r"(d), "r"(stride) : "xmm0", "xmm1", "memory");
        if (h > 2) { s += 2*stride; d += 2*stride; }
    }
    if (h == 1)
        __asm__ volatile("movups (%0), %%xmm0\n\tmovups %%xmm0, (%1)"
                         : : "r"(s), "r"(d) : "xmm0", "memory");
}
static void p3_put8(uint8_t *d, const uint8_t *s, ptrdiff_t stride, int h)
{
    for (; h >= 2; h -= 2) {
        __asm__ volatile("movlps (%0), %%xmm0\n\t"
                         "movhps (%0,%2), %%xmm0\n\t"
                         "movlps %%xmm0, (%1)\n\t"
                         "movhps %%xmm0, (%1,%2)"
                         : : "r"(s), "r"(d), "r"(stride) : "xmm0", "memory");
        if (h > 2) { s += 2*stride; d += 2*stride; }
    }
    if (h == 1)
        __asm__ volatile("movlps (%0), %%xmm0\n\tmovlps %%xmm0, (%1)"
                         : : "r"(s), "r"(d) : "xmm0", "memory");
}

/* floor((a+b)/2) == ~pavgb(~a,~b) in byte lanes. Keep the complemented
 * second row across iterations. Alternating two register pairs avoids
 * copying the previous source, and avoids i386 MMX to GPR spills. */
#define P3_ID(reg) ""
#define P3_INV(reg) "pxor %%mm7, %%" reg "\n\t"
#define P3_LEFT(code) ""
#define P3_BOTH(code) code
#define P3_LOAD(first, second, flip, right) \
    "movq (%[s]), %%" first "\n\t" \
    right("movq 8(%[s]), %%" second "\n\t") \
    flip(first) right(flip(second))
#define P3_ROW(a,b,c,e,flip,right) \
    "add %[pitch], %[s]\n\t" \
    P3_LOAD(c,e,flip,right) \
    "pavgb %%" c ", %%" a "\n\t" \
    right("pavgb %%" e ", %%" b "\n\t") \
    flip(a) right(flip(b)) \
    "movq %%" a ", (%[d])\n\t" \
    right("movq %%" b ", 8(%[d])\n\t") \
    "add %[pitch], %[d]\n\t" \
    "dec %[h]\n\t"
#define P3_Y(fn, flip, right) \
static void fn(uint8_t *d, const uint8_t *s, ptrdiff_t stride, int h) \
{ \
    if (h <= 0) return; \
    __asm__ volatile("pcmpeqb %%mm7, %%mm7\n\t" \
                     P3_LOAD("mm0", "mm1", flip, right) \
                     "1:\n\t" \
                     P3_ROW("mm0","mm1","mm2","mm3",flip,right) \
                     "jz 2f\n\t" \
                     P3_ROW("mm2","mm3","mm0","mm1",flip,right) \
                     "jnz 1b\n\t2:\n\temms" \
                     : [d] "+&r"(d), [s] "+&r"(s), [h] "+&r"(h) \
                     : [pitch] "r"(stride) \
                     : "mm0","mm1","mm2","mm3","mm7","memory","cc"); \
}
P3_Y(p3_ry16,P3_ID,P3_BOTH)
P3_Y(p3_ry8,P3_ID,P3_LEFT)
P3_Y(p3_fy16,P3_INV,P3_BOTH)
P3_Y(p3_fy8,P3_INV,P3_LEFT)
#undef P3_Y
#undef P3_LOAD
#undef P3_ROW
#undef P3_ID
#undef P3_INV
#undef P3_LEFT
#undef P3_BOTH
