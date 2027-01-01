/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Original i686 integer-only inter texture loop. The AV_RB32 loads are
 * identical in extent to UPDATE_CACHE. No state is consumed at a miss.
 * The caller validates the last coefficient before addressing it. */
static inline __attribute__((always_inline)) unsigned
xbox_read_run(const unsigned char *buffer, unsigned *position,
              int *index, short *dst, const unsigned char *scan,
              const XboxVLC *prefix)
{
    unsigned bit = *position, token;
    int i = *index;
#if defined(__i386__)
    __asm__ volatile(
        ".p2align 4\n\t"
        "1:\n\t"
        "movl %%edi, %%eax\n\t"
        "movl %%edi, %%ecx\n\t"
        "shrl $3, %%eax\n\t"
        "andl $7, %%ecx\n\t"
        "movl (%%esi,%%eax), %%eax\n\t"
        "movl %[table], %%ebx\n\t"
        "bswap %%eax\n\t"
        "shll %%cl, %%eax\n\t"
        "shrl $22, %%eax\n\t"
        "movl (%%ebx,%%eax,4), %%eax\n\t"
        "testl %%eax, %%eax\n\t"
        "jz 2f\n\t"
        "movzbl %%al, %%ecx\n\t"
        "addl %%ecx, %%edi\n\t"
        "movzbl %%ah, %%ecx\n\t"
        "addl %%ecx, %%edx\n\t"
        "cmpl $62, %%edx\n\t"
        "jg 2f\n\t"
        "movl %[scan], %%ecx\n\t"
        "movl %[dst], %%ebx\n\t"
        "shrl $16, %%eax\n\t"
        "movzbl (%%ecx,%%edx), %%ecx\n\t"
        "movw %%ax, (%%ebx,%%ecx,2)\n\t"
        "jmp 1b\n\t"
        "2:"
        : "+&D"(bit), "+&d"(i), "=&a"(token)
        : "S"(buffer), [scan]"m"(scan), [dst]"m"(dst), [table]"m"(prefix)
        : "ebx", "ecx", "memory", "cc");
#else
    for (;;) {
        const unsigned char *p = buffer + (bit >> 3);
        unsigned cache = (((unsigned)p[0]<<24) | ((unsigned)p[1]<<16) |
                          ((unsigned)p[2]<<8) | p[3]) << (bit & 7);
        const XboxVLC v = prefix[cache >> 22];
        token = (unsigned)(unsigned short)v.level << 16 |
                ((unsigned)v.run << 8) | v.bits;
        if (!token) break;
        bit += v.bits;
        i += v.run;
        if (i > 62) break;
        dst[scan[i]] = v.level;
    }
#endif
    *position = bit;
    *index = i;
    return token;
}
