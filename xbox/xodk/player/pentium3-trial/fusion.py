# SPDX-License-Identifier: LGPL-2.1-or-later
"""Trial on top of motion.py and chroma.py. Preserve the FFmpeg notices in eighth.c."""
from pathlib import Path
from configure import base,compile,llvm,sp
from motion import generate,slide
import json

def mixed(t,n):
    code=generate(t,n,1,slide)
    for o in range(0,n,8):
        code=code.replace(f'pavgb mm0,qword ptr [esi+{o}]',f'pavgb mm0,qword ptr [edx+{o}]')
    code=code.replace('add esi,ecx',f'add edx,{n}\\nadd esi,ecx')
    code=code.replace('"+a"(h)','"+a"(h), "+d"(mix)')
    return code

def integer(t,n):
    avg=t=='avg'
    reg='mm' if avg else 'xmm'
    mov='movq' if avg else 'movlps'
    code=['.intel_syntax noprefix','lea edx,[ecx+ecx*2]']
    if n==16:code+=['mov eax,4','.p2align 4','1:']
    for part in range(1 if n==16 else 2):
        offsets=[o+('' if col==0 else '+8') for o in ['','+ecx','+ecx*2','+edx'] for col in range(n//8)]
        for i,off in enumerate(offsets):code+=[f'{mov} {reg}{i},[esi{off}]']
        if avg:
            for i,off in enumerate(offsets):code+=[f'pavgb mm{i},[edi{off}]']
        for i,off in enumerate(offsets):code+=[f'{mov} [edi{off}],{reg}{i}']
        if n==16 or part==0:code+=['lea edi,[edi+ecx*4]','lea esi,[esi+ecx*4]']
    if n==16:code+=['dec eax','jnz 1b']
    if avg:code+=['emms']
    code+=['.att_syntax prefix']
    return '''__asm__ volatile('''+json.dumps('\n'.join(code))+'''
        : "+D"(d), "+S"(a)
        : "c"(s)
        : "memory","cc","eax","edx","mm0","mm1","mm2","mm3","mm4","mm5","mm6","mm7",
          "xmm0","xmm1","xmm2","xmm3");'''

def add_mixed(sizes=(8,16),share=True,integer_ops=True):
    s=Path('eighth.c').read_text()
    helpers=''
    for n in sizes:
        for t in ('put','avg'):
            def replace(x,y,body):
                nonlocal s
                func=f'{t}_h264_qpel{n}_mc{x}{y}_mmxext'
                key='{'+func+'(d,a,s);DONE;}'
                assert s.count(key)==1,func
                s=s.replace(key,'{\n'+body+'\n}')
            if integer_ops and (n==8 or t=='avg'):
                replace(0,0,integer(t,n))
            horizontal=mixed(t,n)
            if share:
                helpers+=f'''static av_noinline void join_{t}_{n}(uint8_t *d,const uint8_t *a,int s,const uint8_t *mix){{
                    {horizontal}
                }}\n'''
            for x in [1,2,3]:
                for y in [1,3]:
                    body=f'uint8_t temp[{n*n+(n*48 if x==2 else 0)}] __attribute__((aligned(16)));\n'
                    if x==2:
                        body+=f'ult_put_h264_qpel{n}_hv_lowpass_mmxext(temp,(int16_t*)(temp+{n*n}),a,{n},{n},s);\n'
                    else:
                        body+=f'ult_put_h264_qpel{n}_v_lowpass_mmxext(temp,a+{int(x==3)},{n},s);\n'
                    if y==3:body+='a+=s;\n'
                    body+=f'join_{t}_{n}(d,a,s,temp);' if share else 'const uint8_t *mix=temp;\n'+horizontal
                    replace(x,y,body)
    insert=s.index('#define DONE ')
    s=s[:insert]+helpers+s[insert:]
    return s

# SPDX-License-Identifier: LGPL-2.1-or-later
"""Exact fusion of the legacy FFmpeg six-tap vertical pass and quarter average."""
from pathlib import Path
from configure import compile
import json
def vertical(n,y,avg):
    code=['.intel_syntax noprefix','pxor mm7,mm7','.p2align 4','1:',
          'mov edx,esi','mov ebx,edi','sub esi,ecx','sub esi,ecx',
          'movd mm0,[esi]','movd mm1,[esi+ecx]','lea esi,[esi+ecx*2]',
          'movd mm2,[esi]','movd mm3,[esi+ecx]','lea esi,[esi+ecx*2]',
          'movd mm4,[esi]','add esi,ecx']
    code += [f'punpcklbw mm{k},mm7' for k in range(5)]
    for i in range(n):
        a,b,c,d,e,f=[f'mm{(k+i)%6}' for k in range(6)]
        code+=[f'movq mm6,{c}',f'movd {f},[esi]',f'paddw mm6,{d}','psllw mm6,2',
               f'psubw mm6,{b}',f'psubw mm6,{e}',f'punpcklbw {f},mm7',
               'pmullw mm6,[_ult_pw_5]',f'paddw {a},[_ult_pw_16]','add esi,ecx',
               f'paddw {a},{f}',f'paddw mm6,{a}','psraw mm6,5',
               f'packuswb mm6,{c if y==1 else d}',f'pshufw {a},mm6,0xee',f'pavgb mm6,{a}']
        if avg:code+=[f'movd {a},[edi]',f'pavgb mm6,{a}']
        code+=['movd [edi],mm6','add edi,ecx']
    code+=['lea esi,[edx+4]','lea edi,[ebx+4]','dec eax','jnz 1b','emms','.att_syntax prefix']
    return f'''int groups={n//4};
    __asm__ volatile({json.dumps(chr(10).join(code))}
        : "+D"(d), "+S"(a), "+a"(groups)
        : "c"(s)
        : "memory","cc","edx","ebx","mm0","mm1","mm2","mm3","mm4","mm5","mm6","mm7");'''

def add_vertical(text,sizes=(8,16)):
    for t in ['put','avg']:
        for n in sizes:
            for y in [1,3]:
                key='{'+f'{t}_h264_qpel{n}_mc0{y}_mmxext(d,a,s);DONE;'+'}'
                assert text.count(key)==1,key
                text=text.replace(key,'{\n'+vertical(n,y,t=='avg')+'\n}')
    return text

# SPDX-License-Identifier: LGPL-2.1-or-later
# Adapted MMXEXT HV second pass, FFmpeg n4.4 libavcodec/x86/h264_qpel_8bit.asm.
# Copyright (c) 2004-2005 Michael Niedermayer, Loren Merritt
# Copyright (C) 2012 Daniel Kang. Keep the FFmpeg LGPL notice in the generated file.
from configure import compile
from pathlib import Path
import json
def block(k,x,avg):
    def m(offset):return f'[esi+{offset+k*2}]'
    phase=4 if x==1 else 6
    other=10-phase
    row=[f'movq mm0,{m(0)}',f'movq mm3,{m(8)}',f'movq mm1,{m(2)}',f'movq mm4,{m(10)}',
         'paddw mm0,mm4','paddw mm1,mm3',f'paddw mm3,{m(18)}',f'paddw mm4,{m(16)}',
         f'movq mm6,{m(phase)}',f'movq mm7,{m(phase+8)}',f'movq mm2,{m(other)}',f'movq mm5,{m(other+8)}',
         'paddw mm2,mm6','paddw mm5,mm7',
         'psubw mm0,mm1','psubw mm3,mm4','psraw mm0,2','psraw mm3,2',
         'psubw mm0,mm1','psubw mm3,mm4','paddsw mm0,mm2','paddsw mm3,mm5',
         'psraw mm0,2','psraw mm3,2','psraw mm6,5','psraw mm7,5','paddw mm0,mm2','paddw mm3,mm5',
         'psraw mm0,6','psraw mm3,6','packuswb mm6,mm7','packuswb mm0,mm3','pavgb mm0,mm6']
    if avg:row += [f'pavgb mm0,[edi+{k}]']
    return row+[f'movq [edi+{k}],mm0']
def generate_hv(n,x,avg):
    code=['.intel_syntax noprefix','.p2align 4','1:']
    for k in range(0,n,8):code+=block(k,x,avg)
    code+=['add esi,48','add edi,ecx','dec eax','jnz 1b','emms','.att_syntax prefix']
    return f'''int16_t temp[{n}*24] __attribute__((aligned(16)));
    ult_put_h264_qpel8or16_hv1_lowpass_mmxext(temp,a,{n},s,{n});
    int16_t *in=temp;
    int h={n};
    __asm__ volatile({json.dumps(chr(10).join(code))}
        : "+D"(d), "+S"(in), "+a"(h)
        : "c"(s)
        : "memory","cc","mm0","mm1","mm2","mm3","mm4","mm5","mm6","mm7");'''
def add_hv(text):
    for t in ('put','avg'):
        for n in (8,16):
            for x in (1,3):
                fn=f'{t}_h264_qpel{n}_mc{x}2_mmxext'
                key='{'+fn+'(d,a,s);DONE;}'
                assert text.count(key)==1
                text=text.replace(key,'{\n'+generate_hv(n,x,t=='avg')+'\n}')
    return text

if __name__=='__main__':
    source = add_hv(add_vertical(add_mixed()))
    Path('fusion.c').write_text(source, newline='\n')
    compile('fusion.c','fusion.o',['-Wno-pointer-sign'])
    compile('validate_fusion.c','fusion-test.obj',['-fno-builtin','-fno-strict-aliasing'])
    exe = base / 'test_fusion.exe'
    objs=['fusion-test.obj','refq2.obj','refc.obj','fusion.o','fpel.o','h264_chromamc.o','h264_qpel_8bit.o']
    sp.run([llvm/'lld-link.exe','/out:'+str(exe),'/entry:checkjoin','/nodefaultlib',
            '/machine:x86','/subsystem:console','/safeseh:no',*objs],check=True)
    rc = sp.run([exe],creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS).returncode
    if rc!=19:raise RuntimeError(f'Fusion checks failed {rc}')
    print('PASS 196,608 chroma trial comparisons and 4096 wide qpel comparisons')
