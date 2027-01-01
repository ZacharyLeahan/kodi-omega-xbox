// SPDX-License-Identifier: LGPL-2.1-or-later
// PIII 4:2:0 full integer motion. Keep the 3 planes in one SSE1 invocation.
// 4 luma and 2 rows per chroma plane, bringing in four independent streams of
// first halves before the matching high halves. 16-byte dst alignment required.
static __attribute__((noinline)) void p3_tile(
    unsigned char *dy,unsigned char *du,unsigned char *dv,
    const unsigned char *sy,const unsigned char *su,const unsigned char *sv,
    int pitch,int chroma)
{
    __asm__ volatile(
        ".p2align 4\n\t"
        "movl $4,%%eax\n\t"
        "1:\n\t"
        "movlps (%[s]),%%xmm0\n\t"
        "movlps (%[s],%[p]),%%xmm1\n\t"
        "leal (%[s],%[p],2),%%edx\n\t"
        "movlps (%%edx),%%xmm2\n\t"
        "movlps (%%edx,%[p]),%%xmm3\n\t"
        "movhps 8(%[s]),%%xmm0\n\t"
        "movhps 8(%[s],%[p]),%%xmm1\n\t"
        "movhps 8(%%edx),%%xmm2\n\t"
        "movhps 8(%%edx,%[p]),%%xmm3\n\t"
        "movaps %%xmm0,(%[d])\n\t"
        "movaps %%xmm1,(%[d],%[p])\n\t"
        "leal (%[d],%[p],2),%%edx\n\t"
        "movaps %%xmm2,(%%edx)\n\t"
        "movaps %%xmm3,(%%edx,%[p])\n\t"
        "leal (%[s],%[p],4),%[s]\n\t"
        "leal (%[d],%[p],4),%[d]\n\t"
        "decl %%eax\n\tjnz 1b"
        : [s]"+&r"(sy),[d]"+&r"(dy)
        : [p]"r"(pitch)
        : "cc","memory","eax","edx","xmm0","xmm1","xmm2","xmm3");
    __asm__ volatile(
        "movl $4,%%eax\n\t.p2align 4\n\t2:\n\t"
        "movlps (%[u]),%%xmm4\n\t"
        "movlps (%[v]),%%xmm5\n\t"
        "movlps (%[u],%[p]),%%xmm6\n\t"
        "movlps (%[v],%[p]),%%xmm7\n\t"
        "leal (%[u],%[p],2),%[u]\n\t"
        "leal (%[v],%[p],2),%[v]\n\t"
        "movlps %%xmm4,(%[a])\n\t"
        "movlps %%xmm5,(%[b])\n\t"
        "movlps %%xmm6,(%[a],%[p])\n\t"
        "movlps %%xmm7,(%[b],%[p])\n\t"
        "leal (%[a],%[p],2),%[a]\n\t"
        "leal (%[b],%[p],2),%[b]\n\t"
        "decl %%eax\n\tjnz 2b"
        : [u]"+&r"(su),[v]"+&r"(sv),[a]"+&r"(du),[b]"+&r"(dv)
        : [p]"r"(chroma)
        : "cc","memory","eax","xmm4","xmm5","xmm6","xmm7");
}
