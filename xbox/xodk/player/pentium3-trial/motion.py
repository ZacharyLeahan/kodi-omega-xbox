# SPDX-License-Identifier: LGPL-2.1-or-later
# Integer and horizontal H.264 motion compensation for a 32-bit Pentium III.
# Requires the legacy.c output from trial.py. See the FFmpeg notices there.
import json
from pathlib import Path
from configure import base,compile,llvm,sp

original=base
def slide(o):
    s=f"""movd mm2,[esi+{o-2}]
          movd mm3,[esi+{o-1}]
          punpcklbw mm2,mm7
          punpcklbw mm3,mm7""" if not o else ""
    for i in range(2):
        c=4 if not i else 2
        d=c+1
        l=6-c
        r=l+1
        k=o+i*4
        s+=f"""
          movd mm{i},[esi+{k}]
          movd mm{d},[esi+{k+1}]
          movd mm{c},[esi+{k+2}]
          punpcklbw mm{i},mm7
          punpcklbw mm{d},mm7
          punpcklbw mm{c},mm7
          paddw mm{i},mm{d}
          movd mm{d},[esi+{k+3}]
          paddw mm{r},mm{c}
          psllw mm{i},2
          punpcklbw mm{d},mm7
          psubw mm{i},mm{r}
          paddw mm{l},mm{d}
          pmullw mm{i},mm6
          paddw mm{l},qword ptr [_ult_pw_16]
          paddw mm{i},mm{l}
          psraw mm{i},5"""
    return s+'\n'

def generate(t,n,p,mode):
    phase=p
    s=""".intel_syntax noprefix
           pxor mm7,mm7
           movq mm6,qword ptr [_ult_pw_5]
           .p2align 4
        1:
"""
    for o in range(0,n,8):
        s+=mode(o)
        s+='packuswb mm0,mm1\n'
        if phase!=2:s+=f'pavgb mm0,qword ptr [esi+{o+(phase==3)}]\n'
        if t=='avg':s+=f'pavgb mm0,qword ptr [edi+{o}]\n'
        s+=f'movq [edi+{o}],mm0\n'
    s+="""add esi,ecx
          add edi,ecx
          dec eax
          jnz 1b
          emms
          .att_syntax prefix"""
    s='\n'.join(line.strip() for line in s.splitlines()).replace('+-','-')
    return f'''int h={n};
    __asm__ volatile({json.dumps(s)}
        : "+D"(d), "+S"(a), "+a"(h)
        : "c"(s)
        : "memory","cc","mm0","mm1","mm2","mm3","mm4","mm5","mm6","mm7");
'''
def make(kind, sizes=(8,16), name=None):
    text=(original/'legacy.c').read_text()
    for n in sizes:
        for t in ('put','avg'):
            for p in [1,2,3]:
                func=f'{t}_h264_qpel{n}_mc{p}0_mmxext'
                key='{'+func+'(d,a,s);DONE;}'
                assert text.count(key)==1
                text=text.replace(key,'{'+generate(t,n,p,kind)+'}')
    name=name or kind.__name__
    Path(name+'.c').write_text(text,newline='\n')
    compile(name+'.c',name+'.o',['-Wno-pointer-sign'])

# Whole-pixel 16x16 put. No MMX state is acquired. MOVAPS is optional
# and only for aligned images. MOVUPS covers arbitrary byte displacements.
def code(mov_load,mov_store):
    ins=['lea edx,[ecx+ecx*2]']
    for i in range(4):
        for j,off in enumerate(['','+ecx','+ecx*2','+edx']):
            ins.append(f'{mov_load} xmm{j},[esi{off}]')
        for j,off in enumerate(['','+ecx','+ecx*2','+edx']):
            ins.append(f'{mov_store} [edi{off}],xmm{j}')
        if i!=3:
            ins.extend(['lea edi,[edi+ecx*4]','lea esi,[esi+ecx*4]'])
    s='.intel_syntax noprefix\n'+'\n'.join(ins)+'\n.att_syntax prefix'
    return f'''__asm__ volatile({json.dumps(s)}
        : "+D"(d), "+S"(a)
        : "c"(s)
        : "edx","memory","xmm0","xmm1","xmm2","xmm3");'''
def make_fullpel(output, source, aligned):
    text=Path(source).read_text()
    func='put_h264_qpel16_mc00_mmxext'
    key='{'+func+'(d,a,s);DONE;}'
    assert text.count(key)==1
    body=code('movups','movups')
    if aligned:
        body='if (!(((uintptr_t)d | (uintptr_t)a | (uintptr_t)s) & 15u)) { '+code('movaps','movaps')+' } else { '+body+' }'
    text=text.replace(key,'{'+body+'}')
    Path(output+'.c').write_text(text,newline='\n')
    compile(output+'.c',output+'.o',['-Wno-pointer-sign'])

def validate(name):
    objs = [name + '.o', 'test_qpel.obj', 'refq2.obj', 'refc.obj',
            'fpel.o', 'h264_chromamc.o', 'h264_qpel_8bit.o']
    exe = base / ('check_' + name + '.exe')
    sp.run([llvm / 'lld-link.exe', '/out:' + str(exe), '/entry:verify',
            '/nodefaultlib', '/machine:x86', '/subsystem:console',
            '/safeseh:no', *objs], check=True)
    rc = sp.run([exe], creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS).returncode
    if rc != 19:
        raise RuntimeError(f'{name} check failed {rc}')
    print(name, 'passed 24,576 qpel, 98,304 chroma and 2,048 extended checks')


if __name__ == '__main__':
    make(slide)
    make_fullpel('fp','legacy.c',True)
    make_fullpel('fast','slide.c',True)
    compile('validate_qpel.c','test_qpel.obj',['-fno-builtin'])
    for name in ['slide','fp','fast']:
        validate(name)
