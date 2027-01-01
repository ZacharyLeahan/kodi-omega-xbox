/* SPDX-License-Identifier: LGPL-2.1-or-later
 * 32-bit cdecl inter block reader. The parser owns context setup, codebook,
 * escape handling, reporting, bit counters and malformed final-run checks.
 * Only complete regular signed codes can enter the direct completion path.
 */
#if defined(__i386__) && !defined(DENSE_C_ONLY)
static __attribute__((naked,noinline,used,cdecl)) int
xbox_inter_block(Mpeg4DecContext *ctx, int16_t *block, int n, const XboxVLC *prefix)
{
    __asm__ volatile(
        ".intel_syntax noprefix\n"
        "push ebp\npush ebx\npush edi\npush esi\n"
        "mov eax,[esp+20]\n"             // ctx
        "mov ebx,[esp+24]\n"             // block
        "mov ebp,[esp+32]\n"             // prefix
        "mov edi,[eax+%c[bit]]\n"
        "mov edx,-1\n"
        "test ebp,ebp\n"
        "jz 9f\n"
        "mov ecx,[eax+%c[size]]\n"
        "sub ecx,32\n"
        "js 9f\n"
        "push dword ptr [eax+%c[buffer]]\n"
        "push ecx\n"
        "lea edx,[eax+%c[scan]-1]\n"
        "lea eax,[eax+%c[scan]+62]\n"
        "push eax\n"                      // 0=scan+62, 4=last start, 8=buffer
        ".p2align 4\n"
        "1:\n"
        "cmp edi,[esp+4]\n"
        "ja 8f\n"
        "mov eax,edi\n"
        "mov esi,[esp+8]\n"
        "mov ecx,edi\n"
        "shr eax,3\n"
        "and ecx,7\n"
        "mov esi,[esi+eax]\n"
        "bswap esi\n"
        "shl esi,cl\n"
        "2:\n"
        "mov eax,esi\n"
        "shr eax,22\n"
        "mov ecx,[ebp+eax*4]\n"
        "3:\n"
        "movzx eax,ch\n"
        "add edx,eax\n"
        "cmp edx,[esp]\n"
        "ja 4f\n"
        "movzx eax,cl\n"
        "shl esi,cl\n"
        "add edi,eax\n"
        "shr ecx,16\n"
        "movzx eax,byte ptr [edx]\n"
        "mov [ebx+eax*2],cx\n"
        "test esi,0x000fffff\n"
        "jnz 2b\n"
        "jmp 1b\n"
        "4:\n"
        "test cl,cl\n"
        "jnz 5f\n"
        "sub edx,64\n"                    // Unresolved primary entry.
        "mov eax,esi\n"
        "shr eax,19\n"
        "cmp eax,272\n"
        "jae 8f\n"
        "mov ecx,[ebp+eax*4+4096]\n"
        "test cl,cl\n"
        "jnz 3b\n"
        "jmp 8f\n"
        "5:\n"                            // End marker or a bad crossing.
        "mov eax,edx\n"
        "sub eax,[esp]\n"
        "sub eax,130\n"                   // remove 192, restore scan+62
        "cmp eax,63\n"
        "ja 7f\n"
        "movzx edx,cl\n"
        "add edi,edx\n"
        "mov edx,[esp+32]\n"
        "mov esi,[esp+40]\n"
        "mov [edx+%c[bit]],edi\n"
        "mov [edx+esi*4+%c[last]],eax\n"
        "shr ecx,16\n"
        "movzx eax,byte ptr [edx+eax+%c[scan]]\n"
        "mov [ebx+eax*2],cx\n"
        "xor eax,eax\n"
        "add esp,12\n"
        "pop esi\npop edi\npop ebx\npop ebp\nret\n"
        "7:\n"
        "movzx eax,ch\n"                 // Let FFmpeg process the bad run.
        "sub edx,eax\n"
        "8:\n"
        "sub edx,[esp]\n"
        "add edx,62\n"
        "add esp,12\n"
        "9:\n"                           // Exact primary state, no partial consumption.
        "push edx\n"
        "push edi\n"
        "push ebp\n"
        "push dword ptr [esp+40]\n"
        "push ebx\n"
        "push dword ptr [esp+40]\n"
        "call _dense_fallback\n"
        "add esp,24\n"
        "pop esi\npop edi\npop ebx\npop ebp\nret\n"
        ".att_syntax prefix\n"
        :: [bit]"i"(__builtin_offsetof(Mpeg4DecContext,h.gb.index)),
           [size]"i"(__builtin_offsetof(Mpeg4DecContext,h.gb.size_in_bits)),
           [buffer]"i"(__builtin_offsetof(Mpeg4DecContext,h.gb.buffer)),
           [scan]"i"(__builtin_offsetof(Mpeg4DecContext,h.c.intra_scantable.permutated)),
           [last]"i"(__builtin_offsetof(Mpeg4DecContext,h.c.block_last_index)));
}
#else
static av_noinline int xbox_inter_block(Mpeg4DecContext *ctx,int16_t *block,int n,const XboxVLC *prefix)
{
    const uint8_t *scan=ctx->h.c.intra_scantable.permutated;
    DenseState cursor={ctx->h.gb.index,-1};
    if (prefix && ctx->h.gb.size_in_bits>=32) {
        unsigned tok=dense_run(ctx->h.gb.buffer,&cursor,block,scan+62,prefix,ctx->h.gb.size_in_bits-32);
        if (tok) {
            unsigned idx=(unsigned)cursor.index-192;
            if (idx<=63) {
                block[scan[idx]]=(int16_t)(tok>>16);
                ctx->h.gb.index=cursor.bit;
                ctx->h.c.block_last_index[n]=idx;
                return 0;
            }
            cursor.index-=(tok>>8)&255;
            cursor.bit-=tok&255;
        }
    }
    return dense_fallback(ctx,block,n,prefix,cursor.bit,cursor.index);
}
#endif
