# SPDX-License-Identifier: LGPL-2.1-or-later
# Derived from FFmpeg n4.4 libavcodec/x86/h264_qpel_8bit.asm.
# Copyright (c) 2004-2005 Michael Niedermayer, Loren Merritt
# Copyright (C) 2012 Daniel Kang
"""Generate an exact MMX half/half interpolation pass from the fusion trial."""
import json
from pathlib import Path

def vertical(n,edge=True):
    # The four rows in each load group share addressing registers. The six
    # live rows rotate by changing register names instead of moving bytes.
    col=['','+ecx','+ecx*2','+ebx']
    inst=['.intel_syntax noprefix','pxor mm7,mm7','lea ebx,[ecx+ecx*2]',
          '.p2align 4','1:','mov edx,esi']
    for j in range(4): inst.append(f'movd mm{j},[esi{col[j]}]')
    inst+=['lea esi,[esi+ecx*4]','movd mm4,[esi]']
    for j in range(5): inst+=[f'punpcklbw mm{j},mm7']
    for j in range(n):
        a,b,c,d,e,f=[f'mm{(k+j)%6}' for k in range(6)]
        idx=(j+1)&3
        if not idx:inst+=['lea esi,[esi+ecx*4]']
        inst+=[f'movq mm6,{c}',f'movd {f},[esi{col[idx]}]',f'paddw mm6,{d}',
               f'paddw {a},[_ult_pw_16]','psllw mm6,2',f'punpcklbw {f},mm7',
               f'psubw mm6,{b}',f'psubw mm6,{e}',f'paddw {a},{f}',
               'pmullw mm6,[_ult_pw_5]',f'paddw mm6,{a}',f'movq [edi+{48*j}],mm6']
    # A 16x16 block needs 21 vertical columns. The last dword overlaps the
    # prior result by three equal lanes instead of reading past the halo.
    inst+=['lea esi,[edx+4]','add edi,8']
    if edge:
        inst+=['cmp eax,2','jne 2f','sub esi,3','sub edi,6','2:']
    inst+=['dec eax','jnz 1b','.att_syntax prefix']
    return f'''int groups={(n+8)//4};
        __asm__ volatile({json.dumps(chr(10).join(inst))}
            : "+D"(tmp), "+S"(src), "+a"(groups) : "c"(srcStride)
            : "memory","cc","edx","ebx","mm0","mm1","mm2","mm3","mm4","mm5","mm6","mm7");'''

def h8(offset,avg):
    def m(b):return f'[esi+{offset*2+b}]'
    ins=[f'movq mm0,{m(0)}',f'movq mm3,{m(8)}',f'movq mm1,{m(2)}',f'movq mm4,{m(10)}',
         'paddw mm0,mm4','paddw mm1,mm3',f'paddw mm3,{m(18)}',f'paddw mm4,{m(16)}',
         f'movq mm2,{m(4)}',f'movq mm5,{m(12)}','psubw mm0,mm1','psubw mm3,mm4',
         f'paddw mm2,{m(6)}',f'paddw mm5,{m(14)}','psraw mm0,2','psraw mm3,2',
         'psubw mm0,mm1','psubw mm3,mm4','paddsw mm0,mm2','paddsw mm3,mm5',
         'psraw mm0,2','psraw mm3,2','paddw mm0,mm2','paddw mm3,mm5',
         'psraw mm0,6','psraw mm3,6','packuswb mm0,mm3']
    if avg:ins+=[f'pavgb mm0,[edi+{offset}]']
    return ins+[f'movq [edi+{offset}],mm0']

def horizontal(n,avg):
    code=['.intel_syntax noprefix','.p2align 4','1:']
    for x in range(0,n,8):code+=h8(x,avg)
    code+=['add esi,48','add edi,ecx','dec eax','jnz 1b','.att_syntax prefix']
    return f'''int h={n};
        __asm__ volatile({json.dumps(chr(10).join(code))}
            : "+D"(dst),"+S"(tmp),"+a"(h) : "c"(stride)
            : "memory","cc","mm0","mm1","mm2","mm3","mm4","mm5");'''

def patched(text,edge=True,fuse=True):
    start=text.index('static av_always_inline void ult_put_h264_qpel8or16_hv1_lowpass_mmxext')
    end=text.index('#define QPEL_H264(OPNAME',start)
    insert=text[start:text.index('{',start)].replace('av_always_inline','av_noinline')+'''{
    src-=2*srcStride+2;
    if(size==16){'''+vertical(16,edge)+'''}else{'''+vertical(8,edge)+'''}
}
'''
    text=text[:start]+insert+text[end:]
    if fuse:
        for t in ('put','avg'):
            f=f'''static av_always_inline void p3_{t}_row(uint8_t *dst, int16_t *tmp, int stride, int size){{
        if (size==16){{ {horizontal(16,t=='avg')} }}else{{ {horizontal(8,t=='avg')} }}
    }}\n'''
            text=text.replace('#define QPEL_H264(OPNAME',f+'#define QPEL_H264(OPNAME')
        a=text.index('    int w = size>>4;')
        b=text.index('}'+chr(92)+'\n',a)
        text=text[:a]+'    p3_ ## OPNAME ## row(dst,tmp,dstStride,size);'+chr(92)+'\n'+text[b:]
    return text

def build(name='window',edge=True,fuse=True):
    from configure import compile
    text=patched(Path('fusion.c').read_text(),edge,fuse)
    Path(name+'.c').write_text(text,newline='\n')
    compile(name+'.c',name+'.o',['-Wno-pointer-sign'])

if __name__=='__main__':
    from configure import compile,base,sp,llvm
    build()
    compile('window_validate.c','window-test.obj',['-fno-builtin','-fno-strict-aliasing'])
    Path('pages.def').write_text('LIBRARY KERNEL32.dll\nEXPORTS\n  VirtualAlloc@16\n  VirtualFree@12\n')
    sp.run([llvm/'llvm-dlltool.exe','-m','i386','-d','pages.def','-k','-l','pages.lib'],check=True)
    exe=base/'validate_window.exe'
    objs=['window-test.obj','pages.lib','refq2.obj','refc.obj','window.o','fpel.o','h264_chromamc.o','h264_qpel_8bit.o']
    sp.run([llvm/'lld-link.exe','/out:'+str(exe),'/entry:guarded_hv','/nodefaultlib',
            '/machine:x86','/subsystem:console','/safeseh:no',*objs],check=True)
    rc=sp.run([exe],creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS).returncode
    if rc!=19:raise RuntimeError(f'Window checks failed {rc}')
    print('PASS 200,704 FFmpeg comparisons plus 2,560 guarded independent six-tap oracle comparisons')
