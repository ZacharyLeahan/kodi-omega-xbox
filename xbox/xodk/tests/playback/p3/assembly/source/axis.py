# SPDX-License-Identifier: LGPL-2.1-or-later
"""PIII horizontal and vertical six-tap interpolation. Apply to generated fusion.c."""
import json
from pathlib import Path

def body(code,count,extra=''):
    asm='\n'.join(['.intel_syntax noprefix',*code,'emms','.att_syntax prefix'])
    return '''{
    int iterations=%d;
    __asm__ volatile(%s
        : "+D"(d), "+S"(a), "+a"(iterations)
        : "c"(s)
        : "memory","cc",%s"mm0","mm1","mm2","mm3","mm4","mm5","mm6","mm7");
}'''%(count,json.dumps(asm),extra)

def horizontal(n,phase,avg):
    # Parallel four-lane centers. Carry the high pair into the next 8 pixels.
    c=['pxor mm7,mm7','movq mm6,[_ult_pw_5]','.p2align 4','1:']
    for o in range(0,n,8):
        # A B C D E F G H I J represent 4-byte vectors shifted by one pixel each.
        # At the second half, old I and J become A and B (mm3, mm5).
        a,b,e,f=('mm1','mm3','mm4','mm5') if not o else ('mm3','mm5','mm1','mm4')
        def src(k):return f'[esi{o+k:+}]'
        c+=[f'movq mm0,{src(0)}', f'movq {e},{src(1)}',
            'movq mm2,mm0',f'movq {f},{e}', 'punpcklbw mm0,mm7',f'punpcklbw {e},mm7',
            'punpckhbw mm2,mm7',f'punpckhbw {f},mm7',f'paddw mm0,{e}',f'paddw mm2,{f}']
        if not o:
            c+=[f'movq {a},{src(-2)}',f'movq {b},{src(-1)}',
                f'movq {e},{a}',f'movq {f},{b}',f'punpcklbw {a},mm7',f'punpcklbw {b},mm7',
                'psllw mm0,2',f'punpckhbw {e},mm7','psllw mm2,2',f'punpckhbw {f},mm7']
        else:
            c+=[f'movd {e},{src(2)}',f'movd {f},{src(3)}','psllw mm0,2',
                f'punpcklbw {e},mm7','psllw mm2,2',f'punpcklbw {f},mm7']
        c+=[f'psubw mm0,{b}',f'psubw mm0,{e}',f'movd {b},{src(6)}',
            'pmullw mm0,mm6',f'psubw mm2,{f}',f'punpcklbw {b},mm7',
            f'paddw {a},{f}',f'movd {f},{src(7)}',f'psubw mm2,{b}',
            f'paddw {a},[_ult_pw_16]','pmullw mm2,mm6',f'punpcklbw {f},mm7',
            f'paddw mm0,{a}',f'paddw {e},{f}','psraw mm0,5',f'paddw {e},[_ult_pw_16]',
            f'paddw mm2,{e}','psraw mm2,5','packuswb mm0,mm2']
        if phase!=2:c+=[f'pavgb mm0,{src(1 if phase==3 else 0)}']
        if avg:c+=[f'pavgb mm0,[edi+{o}]']
        c+=[f'movq [edi+{o}],mm0']
    c+=['add esi,ecx','add edi,ecx','dec eax','jnz 1b']
    return body(c,n)

def vertical(n,phase,avg):
    # Rotate six expanded rows. Two passes through a six-row body plus the tail
    # fit in less instruction cache than a fully unrolled 16-row wrapper.
    c=['pxor mm7,mm7','.p2align 4','1:','mov edx,esi','mov ebx,edi',
       'sub esi,ecx','sub esi,ecx','movd mm0,[esi]','movd mm1,[esi+ecx]',
       'lea esi,[esi+ecx*2]','movd mm2,[esi]','movd mm3,[esi+ecx]',
       'lea esi,[esi+ecx*2]','movd mm4,[esi]','add esi,ecx']
    c+=[f'punpcklbw mm{k},mm7' for k in range(5)]
    if n==16:c+=['mov ah,2','2:']
    for row in range(10 if n==16 else 8):
        a,b,u,v,e,f=[f'mm{(row+k)%6}' for k in range(6)]
        c+=[f'movq mm6,{u}',f'movd {f},[esi]',f'paddw mm6,{v}',
            f'paddw {a},[_ult_pw_16]','psllw mm6,2',f'punpcklbw {f},mm7',
            f'psubw mm6,{b}',f'psubw mm6,{e}','pmullw mm6,[_ult_pw_5]',
            f'paddw {a},{f}','add esi,ecx',f'paddw mm6,{a}', 'psraw mm6,5']
        if phase==2:c+=['packuswb mm6,mm6']
        else:c+=[f'packuswb mm6,{u if phase==1 else v}',f'pshufw {a},mm6,0xee',f'pavgb mm6,{a}']
        if avg:c+=[f'movd {a},[edi]',f'pavgb mm6,{a}']
        c+=['movd [edi],mm6','add edi,ecx']
        if n==16 and row==5:c+=['dec ah','jnz 2b']
    c+=['lea esi,[edx+4]','lea edi,[ebx+4]','dec al','jnz 1b']
    return body(c,n//4,'"edx","ebx",')

def apply_axis(text,axes='hv'):
    for n in (8,16):
        for phase in (1,2,3):
            for mode in ('put','avg'):
                for letter,pair,fn in [('h',str(phase)+'0',horizontal),('v','0'+str(phase),vertical)]:
                    if letter not in axes:continue
                    start=f'static void u{mode}_h264_qpel{n}_mc{pair}_mmxext('
                    if text.count(start)!=1: raise ValueError('expected one '+start)
                    first=text.index('{',text.index(start))
                    end=text.index('}',first)+1
                    assert '{' not in text[first+1:end]
                    text=text[:first]+fn(n,phase,mode=='avg')+text[end:]
    return text

if __name__=='__main__':
    import sys
    src,out=sys.argv[1:3]
    Path(out).write_text(apply_axis(Path(src).read_text(),sys.argv[3] if len(sys.argv)>3 else 'hv'),newline='\n')
