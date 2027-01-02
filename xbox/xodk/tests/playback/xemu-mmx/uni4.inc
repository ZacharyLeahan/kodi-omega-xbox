// SPDX-License-Identifier: LGPL-2.1-or-later
static __attribute__((noinline)) void uni4(uint8_t *dst, int stride, int height,
                                           int shift, int weight, int offset) {
  const int bias = offset * (1 << shift) + ((1 << shift) >> 1);
  XB_UNI_BLOCK("movd (%[dst]), %%mm0\n\t"
               "punpcklbw %%mm7, %%mm0\n\t"
               "pmullw %%mm6, %%mm0\n\t"
               "paddsw %%mm5, %%mm0\n\t"
               "psraw %%mm4, %%mm0\n\t"
               "packuswb %%mm0, %%mm0\n\t"
               "movd %%mm0, (%[dst])\n\t");
}
