/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Exact, bounded fast path for FFmpeg's ordinary inter run-level codes.
 * Keep all input pointers at their original offsets on a miss. The producer
 * fills unresolved entries with bits=0, run=64, level=0.
 */
typedef struct DenseState { unsigned bit; int index; } DenseState;
#if defined(__i386__) && !defined(DENSE_C_ONLY)
/* Handwritten cdecl leaf so the register allocator can keep the prefix
 * and destination live even under mandatory stack realignment.
 * EDI bit cursor, EDX address of the current scan entry, EBX destination,
 * EBP coefficient table, ESI aligned reservoir, ECX token, EAX scratch.
 */
static __attribute__((naked,noinline,used,cdecl)) unsigned
dense_run(const uint8_t *buffer, DenseState *state, int16_t *dst,
          const uint8_t *last, const XboxVLC *table, unsigned limit)
{
    __asm__ volatile(
        ".intel_syntax noprefix\n"
        "push ebp\npush ebx\npush edi\npush esi\n"
        "mov eax,[esp+24]\n"
        "mov ebx,[esp+28]\n"
        "mov ebp,[esp+36]\n"
        "mov edi,[eax]\n"
        "mov edx,[eax+4]\n"
        "add edx,[esp+32]\n"
        "sub edx,62\n"
        ".p2align 4\n"
        "1:\n"                         // Refill with byte-based unaligned input.
        "cmp edi,[esp+40]\n"
        "ja 8f\n"
        "mov eax,edi\n"
        "mov esi,[esp+20]\n"
        "mov ecx,edi\n"
        "shr eax,3\n"
        "and ecx,7\n"
        "mov esi,[esi+eax]\n"
        "bswap esi\n"
        "shl esi,cl\n"
        ".p2align 4\n"
        "2:\n"
        "mov eax,esi\n"
        "shr eax,22\n"
        "mov ecx,[ebp+eax*4]\n"
        "3:\n"
        "movzx eax,ch\n"                // EOB, bad runs and misses share a branch.
        "add edx,eax\n"
        "cmp edx,[esp+32]\n"
        "ja 4f\n"
        "movzx eax,cl\n"
        "shl esi,cl\n"
        "add edi,eax\n"
        "shr ecx,16\n"
        "movzx eax,byte ptr [edx]\n"
        "mov [ebx+eax*2],cx\n"
#if DENSE_LONG
        "test esi,0x000fffff\n"
#else
        "test esi,0x007fffff\n"
#endif
        "jnz 2b\n"                      // A low set bit proves that enough bits remain.
        "jmp 1b\n"
        "4:\n"
        "test cl,cl\n"
        "jnz 5f\n"
        "sub edx,64\n"                  // Undo the artificial miss sentinel.
#if DENSE_LONG
        "mov eax,esi\n"
        "shr eax,19\n"
        "cmp eax,272\n"
        "jae 8f\n"
        "mov ecx,[ebp+eax*4+4096]\n"
        "test cl,cl\n"
        "jnz 3b\n"
#endif
        "8:\n"
        "xor ecx,ecx\n"                 // No consumption of the unresolved symbol.
        "5:\n"
        "movzx eax,cl\n"
        "add edi,eax\n"
        "sub edx,[esp+32]\n"
        "add edx,62\n"
        "mov eax,[esp+24]\n"
        "mov [eax],edi\n"
        "mov [eax+4],edx\n"
        "mov eax,ecx\n"
        "pop esi\npop edi\npop ebx\npop ebp\n"
        "ret\n"
        ".att_syntax prefix\n");
}
#else
static inline unsigned
dense_run(const uint8_t *buffer, DenseState *state, int16_t *dst,
          const uint8_t *last, const XboxVLC *table, unsigned limit)
{
    unsigned pos = state->bit;
    int i = state->index;
    const uint8_t *scan = last - 62;
    unsigned token = 0;
    while (pos <= limit) {
        const uint8_t *p = buffer + (pos >> 3);
        uint32_t reservoir = (((uint32_t)p[0]<<24) | ((uint32_t)p[1]<<16) |
                              ((uint32_t)p[2]<<8) | p[3]) << (pos&7);
        do {
            XboxVLC v = table[reservoir >> 22];
#if DENSE_LONG
            if (!v.bits && (reservoir >> 19) < 272)
                v = table[1024 + (reservoir >> 19)];
#endif
            if (!v.bits) goto done;
            i += v.run;
            pos += v.bits;
            if (i > 62) {
                token = (uint32_t)(uint16_t)v.level << 16 | (unsigned)v.run << 8 | v.bits;
                goto done;
            }
            dst[scan[i]] = v.level;
            reservoir <<= v.bits;
        } while (reservoir & (DENSE_LONG ? 0x000fffffu : 0x007fffffu));
    }
done:
    state->bit = pos;
    state->index = i;
    return token;
}
#endif
