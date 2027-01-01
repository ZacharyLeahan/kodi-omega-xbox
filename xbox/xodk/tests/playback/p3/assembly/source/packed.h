// SPDX-License-Identifier: LGPL-2.1-or-later
// FFmpeg's AV_COPY128 alignment holds for the four XODK macroblock vectors.
// 4 packed motion vectors/row, 8 cached vectors/row, stride in vectors.
// No x87 alias or memory operands on the stack. All inputs read before stores.
static inline __attribute__((always_inline)) void
p3_write_rows(void *dst,const void *src,int stride)
{
    int temp;
    __asm__ volatile(
        "movaps   0(%[s]), %%xmm0\n\t"
        "movaps  32(%[s]), %%xmm1\n\t"
        "leal (%[p],%[p],2),%[t]\n\t"
        "movaps  64(%[s]), %%xmm2\n\t"
        "movaps  96(%[s]), %%xmm3\n\t"
        "movaps %%xmm0,(%[d])\n\t"
        "movaps %%xmm1,(%[d],%[p],4)\n\t"
        "movaps %%xmm2,(%[d],%[p],8)\n\t"
        "movaps %%xmm3,(%[d],%[t],4)\n\t"
        : [t]"=&r"(temp)
        : [d]"r"(dst),[s]"r"(src),[p]"r"(stride)
        : "memory","xmm0","xmm1","xmm2","xmm3");
}
// For x = (b<<16)|a, x*257 = b:b:a:a. Keep the middle bytes.
// Source is sl->ref_cache[list]+12, containing 8 bytes per block row.
static inline __attribute__((always_inline)) void
p3_refs(void *dst,const void *src)
{
    unsigned lo,hi;
    __asm__ volatile(
        "movl 0(%[s]),%[a]\n\t"
        "movl 16(%[s]),%[b]\n\t"
        "andl $0xff00ff,%[a]\n\t"
        "andl $0xff00ff,%[b]\n\t"
        "imull $257,%[a],%[a]\n\t"
        "imull $257,%[b],%[b]\n\t"
        "shrl $8,%[a]\n\t"
        "shrl $8,%[b]\n\t"
        "movw %w[a],(%[d])\n\t"
        "movw %w[b],2(%[d])\n\t"
        : [a]"=&r"(lo),[b]"=&r"(hi)
        : [s]"r"(src),[d]"r"(dst)
        : "memory","cc");
}
