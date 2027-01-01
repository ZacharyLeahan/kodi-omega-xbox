# SPDX-License-Identifier: LGPL-2.1-or-later
"""Generate a single alternative to the PIII fusion.c 8-bit 8-wide chroma path."""
from pathlib import Path
import json

def horizontal(lo):
    # A duplicated byte gives 257*p. The high half of its unsigned product
    # by (255*w+1) is exactly p*w for these 8-bit samples and weights.
    hi = lo + 1
    return [
        f'movq mm{lo}, [esi]', 'movq mm4, [esi+1]', 'add esi, ecx',
        f'movq mm{hi}, mm{lo}', 'movq mm5, mm4',
        f'punpcklbw mm{lo}, mm{lo}', 'punpcklbw mm4, mm4',
        f'punpckhbw mm{hi}, mm{hi}', 'punpckhbw mm5, mm5',
        f'pmulhuw mm{lo}, mm6', 'pmulhuw mm4, mm7',
        f'pmulhuw mm{hi}, mm6', 'pmulhuw mm5, mm7',
        f'paddw mm{lo}, mm4', f'paddw mm{hi}, mm5',
    ]

def row(old, avg):
    new=2-old
    # The previous row registers become vertical differences. The entire
    # current horizontal sum survives as the next row's starting point.
    c=horizontal(new)
    c.extend([
        'movq mm4, [_p3_y+ebx*8]', 'movq mm5, [_ult_pw_32]',
        f'psubw mm{old}, mm{new}', f'psubw mm{old+1}, mm{new+1}',
        f'pmulhw mm{old}, mm4', f'pmulhw mm{old+1}, mm4',
        f'paddw mm{old}, mm5', f'paddw mm{old+1}, mm5',
        f'paddw mm{old}, mm{new}', f'paddw mm{old+1}, mm{new+1}',
        f'psrlw mm{old}, 6', f'psrlw mm{old+1}, 6',
        f'packuswb mm{old}, mm{old+1}',
    ])
    if avg:c.append(f'pavgb mm{old}, [edi]')
    c.extend([f'movq [edi], mm{old}', 'add edi, ecx'])
    return c

def code(avg):
    ops=['.intel_syntax noprefix','movq mm6, [_p3_x+edx*8+64]',
         'movq mm7, [_p3_x+edx*8]',*horizontal(0),'.p2align 4','1:',
         *row(0,avg),*row(2,avg),'sub eax, 2','jnz 1b','emms','.att_syntax prefix','']
    payload=json.dumps('\n'.join(ops))
    # Put the smaller vertical weight on the row consumed by PMULHW.
    # This leaves a signed Q16 coefficient in the range [8192,24576].
    return f'''    if (y < 4) {{
        const ptrdiff_t off = h * s;
        a += off;
        d += off - s;
        s = -s;
    }} else {{
        y = 8-y;
    }}
    __asm__ volatile({payload}
        : "+D"(d), "+S"(a), "+a"(h)
        : "c"(s), "d"(x), "b"(y)
        : "memory", "cc", "mm0", "mm1", "mm2", "mm3", "mm4", "mm5", "mm6", "mm7");
    return;}}
'''

def table(name,values):
    data=','.join(str(v) for v in values for _ in range(4))
    return f'static const uint16_t {name}[] __attribute__((used,aligned(32))) = {{{data}}};\n'

def generate(path):
    src=path.read_text()
    marker='static const uint16_t cc_k[64]'
    if src.count(marker)!=1:raise ValueError('Expected fusion.c from the chroma and fusion recipes')
    added=table('p3_x',[255*8*w+1 for w in [*range(8),*range(8,0,-1)]])
    added+=table('p3_y',[8192*v for v in range(4)])
    src=src.replace(marker,added+marker)
    for avg in (False,True):
        sym='ult_avg_h264_chroma_mc8_rnd_mmxext' if avg else 'ult_put_h264_chroma_mc8_rnd_mmx'
        end=src.index('    '+sym+'(d,a,s,h,x,y);DONE;}')
        start=src.rindex('__asm__ volatile(',0,end)
        body=src[start:end]
        if body.count('pmullw')!=20 or '[_cc_k+ebx*8+64]' not in body:
            raise ValueError('Expected generic bilinear phase after all special paths')
        src=src[:start]+code(avg)+src[end:]
    return src

def build_trial():
    # Portable mode runs next to the previous fusion trial in a scratch folder.
    from configure import base,compile,sp,llvm
    path=base/'fusion.c'
    data=generate(path)
    (base/'mulhi.c').write_text(data,newline='\n')
    compile('mulhi.c','mulhi.o',['-Wno-pointer-sign'])
    def globals_for(p):
        return sp.check_output([llvm/'llvm-nm.exe','-g','--defined-only','--format=just-symbols',p],text=True).splitlines()
    if globals_for('mulhi.o')!=globals_for('fusion.o'):
        raise RuntimeError('Unexpected public symbol change')
    objects=['refq2.obj','refc.obj','mulhi.o','fpel.o','h264_chromamc.o','h264_qpel_8bit.o']
    for src,name,entry in [('validate_fusion.c','fusion','checkjoin'),('bilinear.c','bilinear','bilinear')]:
        obj='mh-'+name+'.obj'
        exe=base/('mh-'+name+'.exe')
        compile(src,obj,['-fno-builtin','-fno-strict-aliasing'])
        sp.run([llvm/'lld-link.exe','/out:'+str(exe),'/entry:'+entry,'/nodefaultlib',
                '/machine:x86','/subsystem:console','/safeseh:no',obj,*objects],check=True)
        rc=sp.run([exe],creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS).returncode
        if rc!=19: raise RuntimeError((name,rc))
    cm=(base/'fusion.cmake').read_text()
    if cm.count('/fusion.o')!=1: raise ValueError('Expected one fusion.o')
    (base/'mulhi.cmake').write_text(cm.replace('/fusion.o','/mulhi.o'),newline='\n')
    print('PASS unchanged symbols and 403,456 comparisons')

if __name__=='__main__':
    build_trial()
