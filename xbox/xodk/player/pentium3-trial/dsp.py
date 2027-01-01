# SPDX-License-Identifier: LGPL-2.1-or-later
from configure import *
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
if __name__=='__main__':
 Path('dsp.c').write_text(emit())
 compile('dsp.c','dsp.o')
