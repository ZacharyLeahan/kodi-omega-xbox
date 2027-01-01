# SPDX-License-Identifier: LGPL-2.1-or-later
# Six-tap FFmpeg MMX arithmetic adapted from n4.4 libavcodec/x86/h264_qpel_8bit.asm.
# Copyright 2004-2005 Michael Niedermayer, Loren Merritt and 2012 Daniel Kang.
"""Cache unrounded horizontal prediction and reuse it as the diagonal input."""
from pathlib import Path
import json
def asm(code):
    return json.dumps('\n'.join(['.intel_syntax noprefix',*code,'.att_syntax prefix']).replace('+-','-'))
clobbers='"memory","cc",'+','.join(f'"mm{i}"' for i in range(8))

def first(n):
    # Each vector keeps 4 signed words. E and F are also A and B for the next
    # four-pixel output, so only 4 new loads per subsequent vector are needed.
    code=['pxor mm7,mm7','movq mm6,[_ult_pw_5]','.p2align 4','1:',
          'movd mm2,[esi-2]','movd mm3,[esi-1]',
          'punpcklbw mm2,mm7','punpcklbw mm3,mm7']
    for i in range(n//4):
        a,b,e,f=(2,3,4,5) if not (i&1) else (4,5,2,3)
        x=i*4
        r=i%2
        code+=[f'movd mm{r},[esi+{x}]',f'movd mm{f},[esi+{x+1}]',f'movd mm{e},[esi+{x+2}]',
               f'punpcklbw mm{r},mm7',f'punpcklbw mm{f},mm7',f'punpcklbw mm{e},mm7',
               f'paddw mm{r},mm{f}',f'movd mm{f},[esi+{x+3}]',
               f'paddw mm{b},mm{e}',f'psllw mm{r},2',f'punpcklbw mm{f},mm7',
               f'psubw mm{r},mm{b}',f'paddw mm{a},mm{f}',f'pmullw mm{r},mm6',
               f'paddw mm{a},[_ult_pw_16]',f'paddw mm{r},mm{a}',f'movq [edi+{x*2}],mm{r}']
    code+=['add esi,ecx',f'add edi,{n*2}','dec eax','jnz 1b']
    return f'''static av_noinline void p3_strip_{n}(int16_t *tmp,const uint8_t *a,int s){{
    int rows={n+5}; a-=2*s;
    __asm__ volatile({asm(code)}
        : "+D"(tmp),"+S"(a),"+a"(rows) : "c"(s) : {clobbers});
}}
'''

def second(n,phase,avg):
    code=['.p2align 4','1:']
    for k in range(0,n,8):
        def lane(row,hi=0):return f'[esi+{row*n*2+2*k+8*hi}]'
        center=2 if phase==1 else 3
        other=5-center
        code += [f'movq mm0,{lane(0)}',f'movq mm3,{lane(0,1)}',f'movq mm1,{lane(1)}',f'movq mm4,{lane(1,1)}',
                 f'paddw mm0,{lane(5)}',f'paddw mm3,{lane(5,1)}',
                 f'paddw mm1,{lane(4)}',f'paddw mm4,{lane(4,1)}',
                 f'movq mm6,{lane(center)}',f'movq mm7,{lane(center,1)}',
                 f'movq mm2,{lane(other)}',f'movq mm5,{lane(other,1)}',
                 'psubw mm0,mm1','psubw mm3,mm4','paddw mm2,mm6','paddw mm5,mm7',
                 'psraw mm0,2','psraw mm3,2','psubw mm0,mm1','psubw mm3,mm4',
                 'paddsw mm0,mm2','paddsw mm3,mm5','psraw mm0,2','psraw mm3,2',
                 'psraw mm6,5','psraw mm7,5','paddw mm0,mm2','paddw mm3,mm5',
                 'psraw mm0,6','psraw mm3,6','packuswb mm6,mm7','packuswb mm0,mm3','pavgb mm0,mm6']
        if avg:code+=[f'pavgb mm0,[edi+{k}]']
        code+=[f'movq [edi+{k}],mm0']
    code += [f'add esi,{2*n}','add edi,ecx','dec eax','jnz 1b','emms']
    return f'''    int16_t *cur=tmp; int rows={n};
    __asm__ volatile({asm(code)}
        : "+D"(d),"+S"(cur),"+a"(rows) : "c"(s) : {clobbers});
'''

def patch(text,last=second):
    helpers=first(16)+first(8)
    i=text.index('#define DONE ')
    text=text[:i]+helpers+text[i:]
    for n in [16,8]:
        for phase in [1,3]:
            for op in ['put','avg']:
                key=f'static void u{op}_h264_qpel{n}_mc2{phase}_mmxext('
                assert text.count(key)==1
                i=text.index('{',text.index(key))+1
                j=text.index('}',i)
                body=f'''
    int16_t tmp[{(n+5)*n}] __attribute__((aligned(32)));
    p3_strip_{n}(tmp,a,s);
'''+last(n,phase,op=='avg')
                text=text[:i]+body+text[j:]
    return text
def build(name='strip',last=second):
    from configure import compile
    txt=patch(Path('fusion.c').read_text(),last)
    Path(name+'.c').write_text(txt,newline='\n')
    compile(name+'.c',name+'.o',['-Wno-pointer-sign'])

if __name__=='__main__':
    from configure import compile,base,llvm,sp
    legacy=base
    build()
    from rolling import rolling
    build('rolling',rolling)
    compile('strip_validate.c','strip-test.obj',['-fno-builtin','-fno-strict-aliasing'])
    Path('pages.def').write_text('LIBRARY KERNEL32.dll\nEXPORTS\n  VirtualAlloc@16\n  VirtualFree@12\n')
    sp.run([llvm/'llvm-dlltool.exe','-m','i386','-d','pages.def','-k','-l','pages.lib'],check=True)
    for name in ['strip','rolling']:
        exe=base/f'{name}-pages.exe'
        objs=['strip-test.obj','pages.lib',name+'.o']+[legacy/f for f in 'refq2.obj refc.obj fpel.o h264_chromamc.o h264_qpel_8bit.o'.split()]
        sp.run([llvm/'lld-link.exe','/out:'+str(exe),'/entry:guarded_hv','/nodefaultlib',
                '/machine:x86','/subsystem:console','/safeseh:no',*objs],check=True)
        rc=sp.run([exe],creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS).returncode
        if rc!=19:raise RuntimeError((name,rc))
        print(name,'PASS 200,704 FFmpeg checks and 4,096 independent arithmetic + page guards')
