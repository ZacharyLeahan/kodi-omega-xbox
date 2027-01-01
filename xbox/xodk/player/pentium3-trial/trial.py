# SPDX-License-Identifier: LGPL-2.1-or-later
from configure import *
def const():
 return '\n'.join(f'__attribute__((aligned(32))) const unsigned {t} ult_{x}_{v}[{sz}]={{'+','.join([str(v)]*sz)+'};' for t,x,sz,vv in [('short','pw',16,[1,3,4,5,8,16,32,64]),('char','pb',32,[0,1,3])] for v in vv)
def qpel():
 s=Path('src/h264_qpel.c').read_text().splitlines(True)
 if not s[390].startswith('QPEL_H264(avg_'):raise ValueError('expected FFmpeg n4.4 source')
 c=''.join(s[:391]).replace('#include "libavcodec/h264dec.h"','#include "libavutil/avassert.h"').replace('#include "fpel.h"',Path('src/fpel.h').read_text())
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
if __name__=='__main__':
 Path('legacy.c').write_text(qpel())
 compile('legacy.c','legacy.o',['-Wno-pointer-sign'])
