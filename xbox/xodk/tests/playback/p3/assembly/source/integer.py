# SPDX-License-Identifier: LGPL-2.1-or-later
"""Original 32-bit cdecl 16x16 luma copy. Splice after generation of fusion.c."""
import json
from pathlib import Path

def apply_integer(text):
    prefix='static void uput_h264_qpel16_mc00_mmxext('
    if text.count(prefix)!=1:raise ValueError('expected one '+prefix)
    first=text.index(prefix)
    brace=text.index('{',first)
    level=1
    end=brace+1
    while level:
        level+=(text[end]=='{')-(text[end]=='}')
        end+=1
    # No MMX instructions. Leave x87 state alone. The normal destination and
    # pitch are aligned, the motion vector can select any source byte.
    lines=['.intel_syntax noprefix','mov eax,[esp+4]','mov ecx,[esp+12]',
           'mov edx,[esp+8]','test al,15','jnz 1f','test cl,15','jnz 1f']
    # Interleave independent low halves before high halves.  No speculative
    # reads outside each row.  Advance two pointers by two signed strides.
    for pair in range(8):
        x,y=(pair%4)*2,(pair%4)*2+1
        lines+=[f'movlps xmm{x},[edx]',f'movlps xmm{y},[edx+ecx]',
                f'movhps xmm{x},[edx+8]',f'movhps xmm{y},[edx+ecx+8]']
        if pair!=7:lines+=['lea edx,[edx+ecx*2]']
        lines+=[f'movaps [eax],xmm{x}',f'movaps [eax+ecx],xmm{y}']
        if pair!=7:lines+=['lea eax,[eax+ecx*2]']
    # Tiny cold loop for odd pitches or misaligned destinations. Stack-local
    # counter so there is no callee-saved register and no argument mutation.
    lines+=['ret','1:','push 8','2:','movups xmm0,[edx]','movups xmm1,[edx+ecx]',
            'lea edx,[edx+ecx*2]','movups [eax],xmm0','movups [eax+ecx],xmm1',
            'lea eax,[eax+ecx*2]','dec dword ptr [esp]','jnz 2b','add esp,4',
            'ret','.att_syntax prefix']
    signature=text[first:brace].replace('static void','static __attribute__((naked,cdecl)) void')
    body='{\n    __asm__ volatile('+json.dumps('\n'.join(lines))+');\n}'
    return text[:first]+signature+body+text[end:]

if __name__=='__main__':
    import sys
    src,out=sys.argv[1:3]
    Path(out).write_text(apply_integer(Path(src).read_text()),newline='\n')
