# SPDX-License-Identifier: LGPL-2.1-or-later
"""Generate the i386 MMX/MMXEXT/SSE1 adapters from the verified n4.4 sources.

Keep FFmpeg's source notices in the generated C. The private ult_ prefix
prevents duplicate definitions beside the application's modern libraries.
All ABI-facing MMX entries restore x87 state before returning.
"""
from pathlib import Path
import json
import re


def require_one(text, marker):
    if text.count(marker) != 1:
        raise ValueError(f"Unexpected FFmpeg dispatch wrapper {marker}")


def const():
 return '\n'.join(f'__attribute__((aligned(32))) const unsigned {t} ult_{x}_{v}[{sz}]={{'+','.join([str(v)]*sz)+'};' for t,x,sz,vv in [('short','pw',16,[1,3,4,5,8,16,32,64]),('char','pb',32,[0,1,3])] for v in vv)
def qpel():
 s=Path('src/h264_qpel.c').read_text(encoding="utf-8").splitlines(True)
 if not s[390].startswith('QPEL_H264(avg_'):raise ValueError('expected FFmpeg n4.4 source')
 c=''.join(s[:391]).replace('#include "libavcodec/h264dec.h"','#include "libavutil/avassert.h"').replace('#include "fpel.h"',Path('src/fpel.h').read_text(encoding="utf-8"))
 c+='H264_MC_4816(mmxext)\n#endif\n'
 c=re.sub(r'\bff_','ult_',c)
 c+='\n#include "libavcodec/h264chroma.h"\n#include "libavcodec/h264dsp.h"\n'
 c+=const()+'\n'
 c+='#define DONE __asm__ volatile("emms" ::: "memory")\n'
 eq=[]
 for t in ('put','avg'):
  for i,n in enumerate((16,8,4)):
   mov='movd' if n==4 else 'movq'
   # 4-byte path uses exact-width loads too.
   op=f'{mov} (%0), %%mm0; {mov} (%1), %%mm1; pavgb %%mm1, %%mm0; '
   if t=='avg':op+=f'{mov} (%2), %%mm1; pavgb %%mm1, %%mm0; '
   op+=f'{mov} %%mm0, (%2)'
   c+=f'''void ult_{t}_pixels{n}_l2_mmxext(uint8_t *d,const uint8_t *a,const uint8_t *b,int ds,int as,int h){{
     for(int i=0;i<h;i++,d+=ds,a+=as,b+={n})for(int x=0;x<{n};x+=8)
      __asm__ volatile("{op}"::"r"(a+x),"r"(b+x),"r"(d+x):"mm0","mm1","memory");
   }}\n'''
   for k in range(16):
    f=f'{t}_h264_qpel{n}_mc{k%4}{k//4}_mmxext'
    c+=f'static void u{f}(uint8_t* d,const uint8_t* a,ptrdiff_t s){{{f}(d,a,s);DONE;}}\n'
    eq.append(f'c->{t}_h264_qpel_pixels_tab[{i}][{k}]=u{f};')
 c+='void ff_h264qpel_init_x86(H264QpelContext *c,int b){if(b!=8)return;\n'+'\n'.join(eq)+'\n}\n'
 eq=[]
 for t in ('put','avg'):
  for i,n in enumerate((8,4,2)):
   f=f'ult_{t}_h264_chroma_mc{n}'+('_rnd' if n==8 else '')+('_mmx' if t=='put' and i!=2 else '_mmxext')
   args='uint8_t* d,const uint8_t* a,ptrdiff_t s,int h,int x,int y'
   c+=f'void {f}({args});\nstatic void u{f}({args}){{{f}(d,a,s,h,x,y);DONE;}}\n'
   eq.append(f'c->{t}_h264_chroma_pixels_tab[{i}]=u{f};')
 c+='void ff_h264chroma_init_x86(H264ChromaContext *c,int b){if(b!=8)return;\n'+'\n'.join(eq)+'\n}\n'
 return c


def emit():
 e=[]
 s='''// SPDX-License-Identifier: LGPL-2.1-or-later
// MMX register lifetime is limited to each DSP entry.
#include "libavcodec/h264dsp.h"
#define DONE __asm__ volatile("emms" ::: "memory")
'''
 def generate(field,name,args,call,call2=None):
  nonlocal s
  s+=f'void {name}({args});\nstatic void u{name}({args}){{{name}({call});'+(f'{name}({call2});' if call2 else '')+'DONE;}\n'
  e.append(f'c->{field}=u{name};')
 for field in ('idct_add','idct8_add','idct_dc_add','idct8_dc_add','idct_add16','idct8_add4','idct_add8','idct_add16intra'):
  f='ult_h264_'+field+'_8_mmx'+('' if field in ('idct_add','idct8_add') else 'ext')
  if field.endswith('add'):
   generate(field,f,'uint8_t* d,int16_t* p,ptrdiff_t s','d,p,s')
  else:
   generate(field,f,'uint8_t*'+('*' if field=='idct_add8' else '')+' d,const int* ofs,int16_t* p,ptrdiff_t s,const uint8_t* nz','d,ofs,p,s,nz')
 for plane in ('luma','chroma'):
  for direction in ('v','h'):
   for intra in ('','_intra'):
    split=plane=='luma' and direction=='v'
    f=f'ult_deblock_{direction}'+('8' if split else '')+f'_{plane}{intra}_8_mmxext'
    generate(direction+'_loop_filter_'+plane+intra,f,'uint8_t* p, ptrdiff_t s, int a, int b'+('' if intra else ', int8_t* t'),'p,s,a,b'+('' if intra else ',t'),('p+8,s,a,b'+('' if intra else ',t+2')) if split else None)
 s+='''void ult_h264_loop_filter_strength_mmxext(int16_t bs[2][4][4],uint8_t *nnz,int8_t ref[2][40],int16_t mv[2][40][2],int d,int edges,int step,int y,int x,int field);
static void strength(int16_t bs[2][4][4],uint8_t *nnz,int8_t ref[2][40],int16_t mv[2][40][2],int d,int edges,int step,int y,int x,int field) {
 ult_h264_loop_filter_strength_mmxext(bs,nnz,ref,mv,d,edges,step,y,x,field);DONE;
}
void ff_h264dsp_init_x86(H264DSPContext *c,int b,int chroma) {
 if(b!=8 || chroma!=1)return;
 c->loop_filter_strength=strength;
'''+'\n'.join(e)+'\n}\n'
 return s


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
    text=Path('legacy.c').read_text(encoding="utf-8")
    for n in sizes:
        for t in ('put','avg'):
            for p in [1,2,3]:
                func=f'{t}_h264_qpel{n}_mc{p}0_mmxext'
                key='{'+func+'(d,a,s);DONE;}'
                require_one(text, key)
                text=text.replace(key,'{'+generate(t,n,p,kind)+'}')
    name=name or kind.__name__
    Path(name+'.c').write_text(text,encoding="utf-8", newline='\n')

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
    text=Path(source).read_text(encoding="utf-8")
    func='put_h264_qpel16_mc00_mmxext'
    key='{'+func+'(d,a,s);DONE;}'
    require_one(text, key)
    body=code('movups','movups')
    if aligned:
        body='if (!(((uintptr_t)d | (uintptr_t)a | (uintptr_t)s) & 15u)) { '+code('movaps','movaps')+' } else { '+body+' }'
    text=text.replace(key,'{'+body+'}')
    Path(output+'.c').write_text(text,encoding="utf-8", newline='\n')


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

def make_chroma(src,name,table=False,special=True):
    text=Path(src).read_text(encoding="utf-8")
    pos=text.index('void ult_put_h264_chroma_mc8_rnd_mmx(')
    constants=','.join([str(i) for i in list(range(8))+list(range(8,0,-1)) for _ in range(4)])
    text=text[:pos]+'static const uint16_t cc_k[64] __attribute__((aligned(32), used))={'+constants+'};\n'+text[pos:]
    for avg in [False,True]:
        fn='ult_avg_h264_chroma_mc8_rnd_mmxext' if avg else 'ult_put_h264_chroma_mc8_rnd_mmx'
        match='{'+fn+'(d,a,s,h,x,y);DONE;}'
        require_one(text, match)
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
    Path(name+'.c').write_text(text,encoding="utf-8", newline='\n')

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
    s=Path('eighth.c').read_text(encoding="utf-8")
    helpers=''
    for n in sizes:
        for t in ('put','avg'):
            def replace(x,y,body):
                nonlocal s
                func=f'{t}_h264_qpel{n}_mc{x}{y}_mmxext'
                key='{'+func+'(d,a,s);DONE;}'
                require_one(s, key)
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
                require_one(text, key)
                text=text.replace(key,'{\n'+vertical(n,y,t=='avg')+'\n}')
    return text

# SPDX-License-Identifier: LGPL-2.1-or-later
# Adapted MMXEXT HV second pass, FFmpeg n4.4 libavcodec/x86/h264_qpel_8bit.asm.
# Copyright (c) 2004-2005 Michael Niedermayer, Loren Merritt
# Copyright (C) 2012 Daniel Kang. Keep the FFmpeg LGPL notice in the generated file.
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
                require_one(text, key)
                text=text.replace(key,'{\n'+generate_hv(n,x,t=='avg')+'\n}')
    return text



if __name__ == "__main__":
    Path("legacy.c").write_text(qpel(), encoding="utf-8", newline="\n")
    make(slide)
    make_fullpel("fast", "slide.c", True)
    make_chroma("fast.c", "eighth", True)
    Path("fusion.c").write_text(add_hv(add_vertical(add_mixed())), encoding="utf-8", newline="\n")
    Path("dsp.c").write_text(emit(), encoding="utf-8", newline="\n")
