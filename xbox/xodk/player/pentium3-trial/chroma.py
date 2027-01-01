# SPDX-License-Identifier: LGPL-2.1-or-later
"""Build the inter-prediction trial over the exact full-pixel and qpel baseline."""
from pathlib import Path
import json
from configure import base, compile, sp, llvm

def asm(code, add=''):
    body = '.intel_syntax noprefix\n' + '\n'.join(code) + '\n.att_syntax prefix\n'
    return f'''__asm__ volatile({json.dumps(body)}
        : "+D"(d), "+S"(a), "+a"(h)
        : "c"(s){add}
        : "memory", "cc", "mm0", "mm1", "mm2", "mm3", "mm4", "mm5", "mm6", "mm7",
          "xmm0", "xmm1", "xmm2", "xmm3"); return;'''

def plain(avg):
    code=['lea edx,[ecx+ecx*2]']
    for i in range(2):
        for j,off in enumerate(['','+ecx','+ecx*2','+edx']):
            code += [f'movq mm{j},[esi{off}]' if avg else f'movlps xmm{j},[esi{off}]']
        for j,off in enumerate(['','+ecx','+ecx*2','+edx']):
            if avg: code += [f'pavgb mm{j},[edi{off}]']
            code += [f'movq [edi{off}],mm{j}' if avg else f'movlps [edi{off}],xmm{j}']
        if i==0:code+=['lea edi,[edi+ecx*4]','lea esi,[esi+ecx*4]']
    if avg:code+=['emms']
    return asm(code).replace('"memory",','"edx", "memory",')

def store(out,avg):
    return ([f'pavgb mm{out},[edi]'] if avg else [])+[f'movq [edi],mm{out}','add edi,ecx']

def horizontal(i,half,table):
    c=[f'movq mm{i},[esi]','movq mm4,[esi+1]','add esi,ecx',
       f'movq mm{i+1},mm{i}','movq mm5,mm4',
       f'punpcklbw mm{i},mm7','punpcklbw mm4,mm7',f'punpckhbw mm{i+1},mm7','punpckhbw mm5,mm7']
    if not half:
        if table:
            c+=[f'pmullw mm{i},mm6','pmullw mm4,[_cc_k+edx*8]',f'pmullw mm{i+1},mm6','pmullw mm5,[_cc_k+edx*8]']
        else:
            c+=[f'psubw mm4,mm{i}',f'psubw mm5,mm{i+1}','pmullw mm4,mm6','pmullw mm5,mm6',
                f'psllw mm{i},3',f'psllw mm{i+1},3']
    return c+[f'paddw mm{i},mm4',f'paddw mm{i+1},mm5']

def bilinear(avg,hx,hy,table):
    code=['pxor mm7,mm7']
    params=''
    if not hx:
        params+=', "d"(x)'
        if table:code+=['movq mm6,[_cc_k+edx*8+64]']
        else:code+=['movd mm6,edx','pshufw mm6,mm6,0']
    if not hy:params+=', "b"(y)'
    bias='_cc_k+16' if hx and hy else '_ult_pw_8' if hx or hy else '_ult_pw_32'
    shift=2 if hx and hy else 4 if hx or hy else 6
    code+=horizontal(0,hx,table)+['.p2align 4','1:']
    for old in [0,2]:
        new=2-old
        code+=horizontal(new,hx,table)
        if hy:
            for k in [0,1]:
                code+=[f'paddw mm{old+k},[{bias}]',f'paddw mm{old+k},mm{new+k}']
        elif table:
            for k in [0,1]:code+=[f'pmullw mm{old+k},[_cc_k+ebx*8+64]',f'movq mm{4+k},mm{new+k}']
            for k in [0,1]:code+=[f'pmullw mm{4+k},[_cc_k+ebx*8]',f'paddw mm{old+k},[{bias}]']
            for k in [0,1]:code+=[f'paddw mm{old+k},mm{4+k}']
        else:
            for k in [0,1]:code+=[f'movq mm{4+k},mm{new+k}',f'psubw mm{4+k},mm{old+k}']
            for k in [0,1]:code+=[f'pmullw mm{4+k},[_cc_k+ebx*8]',f'psllw mm{old+k},3']
            for k in [0,1]:code+=[f'paddw mm{old+k},[{bias}]',f'paddw mm{old+k},mm{4+k}']
        code+=[f'psrlw mm{old},{shift}',f'psrlw mm{old+1},{shift}',f'packuswb mm{old},mm{old+1}']
        code+=store(old,avg)
    code+=['sub eax,2','jnz 1b','emms']
    return asm(code,params)

def make(src,name,table=False,special=True):
    text=Path(src).read_text()
    pos=text.index('void ult_put_h264_chroma_mc8_rnd_mmx(')
    constants=','.join([str(i) for i in list(range(8))+list(range(8,0,-1)) for _ in range(4)])
    text=text[:pos]+'static const uint16_t cc_k[64] __attribute__((aligned(32), used))={'+constants+'};\n'+text[pos:]
    for avg in [False,True]:
        fn='ult_avg_h264_chroma_mc8_rnd_mmxext' if avg else 'ult_put_h264_chroma_mc8_rnd_mmx'
        match='{'+fn+'(d,a,s,h,x,y);DONE;}'
        assert text.count(match)==1
        code='{\n    if(h==8 && !(x|y)) {'+plain(avg)+'}\n'
        code+='    if (h<=0) return;\n'
        op = '((unsigned)d[i]+a[i]+1)>>1' if avg else 'a[i]'
        code+='    if (!(x|y)) { for (;h;h--,a+=s,d+=s) for(int i=0;i<8;i++) d[i]='+op+'; return; }\n'
        code+='    if (!x || !y) { int step=x?1:s,w=x|y; if (w==4) {'+linear(avg,True)+'}\n'+linear(avg,False)+'}\n'
        code+='    if (!(h&1)) {\n'
        if special:
            for x,y,key in [(True,True,'x==4 && y==4'),(True,False,'x==4'),(False,True,'y==4')]:
                code+='    if ('+key+') {'+bilinear(avg,x,y,table)+'}\n'
        code+=bilinear(avg,False,False,table)+'}\n    '+fn+'(d,a,s,h,x,y);DONE;}\n'
        text=text.replace(match,code)
    Path(name+'.c').write_text(text,newline='\n')
    compile(name+'.c',name+'.o',['-Wno-pointer-sign'])

def average(avg,w):
    # m0 is dominant, m1 is minor, m2 is the complement of dominant.
    code=['pcmpeqb mm7,mm7','.p2align 4','1:','movq mm0,[esi]','movq mm1,[esi+edx]',
          'add esi,ecx','movq mm2,mm0','pxor mm1,mm7','pxor mm2,mm7']
    if w==1:
        code+=['pavgb mm1,mm2','pavgb mm1,mm2','pxor mm1,mm7','pavgb mm0,mm1']
    else:
        code+=['pavgb mm2,mm1']
        if w==3:code+=['pavgb mm2,mm1']
        code+=['pxor mm2,mm7','pavgb mm0,mm2']
    code+=store(0,avg)+['dec eax','jnz 1b','emms']
    return asm(code,', "d"(step)')

def linear(avg,half):
    if half:
        return asm(['.p2align 4','1:', 'movq mm0,[esi]', 'pavgb mm0,[esi+edx]', 'add esi,ecx']+
                   store(0,avg)+['dec eax','jnz 1b','emms'], ', "d"(step)')
    return '''if (w > 4) { a+=step; step=-step; w=8-w; }
        if(w==1) { '''+average(avg,1)+''' }
        if(w==2) { '''+average(avg,2)+''' }
        '''+average(avg,3)


def validate():
    compile('validate_chroma.c', 'chroma-test.obj', ['-fno-builtin', '-fno-strict-aliasing'])
    exe = base / 'check_chroma.exe'
    objs = ['chroma-test.obj','refq2.obj','refc.obj','eighth.o',
            'fpel.o','h264_chromamc.o','h264_qpel_8bit.o']
    sp.run([llvm / 'lld-link.exe', '/out:'+str(exe), '/entry:verify', '/machine:x86',
            '/nodefaultlib', '/subsystem:console', '/safeseh:no', *objs], check=True)
    rc = sp.run([exe], creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS).returncode
    if rc != 19:
        raise RuntimeError(f'Chroma validation failed {rc}')
    print('PASS 24,576 qpel, 98,304 chroma, 8,192 wide chroma, 65,536 ordered pair blocks')


if __name__=='__main__':
    make('fast.c', 'eighth', True)
    validate()
