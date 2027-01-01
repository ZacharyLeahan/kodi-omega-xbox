# SPDX-License-Identifier: LGPL-2.1-or-later
"""Controlled variants of FFmpeg xbox_idct.asm (see retained copyright and license)."""
import os,re,sys,subprocess as sp
from pathlib import Path
here=Path(__file__).parent.resolve()
ff=Path(os.environ['FFMPEG_REF']).resolve()
x=ff/'libavcodec/x86'
nasm=Path(os.environ['NASM_EXE'])
def command(*args):
    sp.run([*args],cwd=here,check=True)
def replace(s,u,v):
    if s.count(u)!=1:raise RuntimeError((u,s.count(u)))
    return s.replace(u,v)
def tail(s):
    # Real MPEG4 film residuals with activity in rows 5 or 7 almost always have
    # rows 1/3 and 2/6 too. In that case use the full exact transform. For a
    # missed zero pair its H pass is (0 + 1024) >> 11, i.e. exact 0. An empty
    # 5/7 pair leaves the four existing sparse column cases in force.
    i=s.index('%macro Z_COND_IDCT')
    j=s.index('    movq            mm4, mm0',i)
    k=s.index('    movq            mm4, [coeffs + 16]',j)
    s=s[:j]+'%ifnidn %8, ALWAYS\n'+s[j:k]+'%endif\n'+s[k:]
    i=s.index('    Z_COND_IDCT  32,')
    j=s.index('    IDCT1 [rsp',i)
    k=s.index('    ALIGN 16',j)
    def sec(n):
        a=s.index('    IDCT'+str(n)+' ',k)
        b=s.index('    jmp %%9',a)+len('    jmp %%9\n')
        return s[a:b]
    m=s.index('    IDCT8 rsp',k)
    return s[:i]+'''    Z_COND_IDCT  96, 104, 112, 120, rsp + 96, null, 11, %%tail_empty
    Z_COND_IDCT  32,  40,  48,  56, rsp + 32, null, 11, ALWAYS
    Z_COND_IDCT  64,  72,  80,  88, rsp + 64, null, 11, ALWAYS
'''+s[j:k]+'''    ALIGN 16
    %%tail_empty:
    Z_COND_IDCT  32,  40,  48,  56, rsp + 32, null, 11, %%only_even
    Z_COND_IDCT  64,  72,  80,  88, rsp + 64, null, 11, %%only_odd
'''+sec(7)+'''    ALIGN 16
    %%only_odd:
'''+sec(5)+'''    ALIGN 16
    %%only_even:
    Z_COND_IDCT  64,  72,  80,  88, rsp + 64, null, 11, %%only_first
'''+sec(6)+'''    ALIGN 16
    %%only_first:
'''+s[m:]
def flat(s):
    # The first horizontal shortcut duplicates a pair over all columns.
    # If the other three row pairs are zero, one vertical butterfly is enough.
    # Preserve row 4, i16 saturation, original wrapping arithmetic, block writes.
    trigger='    packssdw        mm0, mm0\n    movq           [%5], mm0'
    s=replace(s,trigger,'''    packssdw        mm0, mm0
%ifdef DC_PUT
    movq mm1,[blockq+32]
    movq mm2,[blockq+40]
    movq mm3,[blockq+48]
    movq mm4,[blockq+56]
    por mm1,[blockq+64]
    por mm2,[blockq+72]
    por mm3,[blockq+80]
    por mm4,[blockq+88]
    por mm1,[blockq+96]
    por mm2,[blockq+104]
    por mm3,[blockq+112]
    por mm4,[blockq+120]
    por mm1,mm2
    por mm3,mm4
    por mm1,mm3
    packssdw mm1,mm1
    movd t0d,mm1
    test t0d,t0d
    jz ..@flat_put
%endif
    movq           [%5], mm0''')
    s=replace(s,'    IDCT\n    lea lsize3q','%define DC_PUT 1\n    IDCT\n%undef DC_PUT\n    lea lsize3q')
    return replace(s,'    PUT_PIXELS_CLAMPED_HALF 64\n    emms\nRET','''    PUT_PIXELS_CLAMPED_HALF 64
    emms
RET
ALIGN 16
..@flat_put:
    movq mm4,mm0
    pmaddwd mm4,[coeffs+16]
    pmaddwd mm0,[coeffs+24]
    psrad mm4,20
    psrad mm0,20
    packssdw mm4,mm4
    packssdw mm0,mm0
    lea lsize3q,[lsizeq+lsizeq*2]
    movq [blockq+0],mm4
    movq [blockq+8],mm4
    movq [blockq+16],mm0
    movq [blockq+24],mm0
    movq [blockq+32],mm0
    movq [blockq+40],mm0
    movq [blockq+48],mm4
    movq [blockq+56],mm4
    movq [blockq+64],mm4
    movq [blockq+72],mm4
    movq [blockq+80],mm0
    movq [blockq+88],mm0
    movq [blockq+96],mm0
    movq [blockq+104],mm0
    movq [blockq+112],mm4
    movq [blockq+120],mm4
    packuswb mm4,mm4
    packuswb mm0,mm0
    movq [pixelsq],mm4
    movq [pixelsq+lsizeq],mm0
    movq [pixelsq+lsizeq*2],mm0
    movq [pixelsq+lsize3q],mm4
    lea pixelsq,[pixelsq+lsizeq*4]
    movq [pixelsq],mm4
    movq [pixelsq+lsizeq],mm0
    movq [pixelsq+lsizeq*2],mm0
    movq [pixelsq+lsize3q],mm4
    emms
RET''')
def lean(s):
    # MMX accepts a memory source for destination accumulation. Preserve the
    # untouched 8x8 residual post-state and signed clipping before packuswb.
    a=s.index('%macro ADD_PIXELS_CLAMPED 1')
    b=s.index('%endmacro',a)
    return s[:a]+'''%macro ADD_PIXELS_CLAMPED 1
    movq m0, [pixelsq]
    movq m1, [pixelsq+lsizeq]
    movq m2, m0
    movq m3, m1
    punpcklbw m0,m4
    punpckhbw m2,m4
    punpcklbw m1,m4
    punpckhbw m3,m4
    paddsw m0,[blockq+0+%1]
    paddsw m2,[blockq+8+%1]
    paddsw m1,[blockq+16+%1]
    paddsw m3,[blockq+24+%1]
    packuswb m0,m2
    packuswb m1,m3
    movq [pixelsq],m0
    movq [pixelsq+lsizeq],m1
'''+s[b:]
def share(s):
    # Same prologue registers and same 128-byte scratch region, +4 for return PC.
    i=s.index('%macro IDCT 0')
    j=s.index('%endmacro',i)
    m=s[i:j].replace('IDCT 0','IDCT_SHARED 0').replace('rsp + ','rsp + 4 + ')
    s=s[:i]+m+'%endmacro\n'+s[i:]
    s=replace(s,'pixels, lsize, block, lsize3, t0\n    IDCT','pixels, lsize, block, t0, lsize3\n    call ..@idct_shared')
    s=replace(s,'pixels, lsize, block, t0\n    IDCT','pixels, lsize, block, t0\n    call ..@idct_shared')
    return s+'\nALIGN 16\n..@idct_shared:\n    IDCT_SHARED\n    ret\n'
def make(name):
    s=(x/'xbox_idct.asm').read_text()
    opts=name.split('-')
    if not set(opts)<=set('base tail flat lean share'.split()):raise ValueError(name)
    if 'tail' in opts:s=tail(s)
    if 'flat' in opts:s=flat(s)
    if 'lean' in opts:s=lean(s)
    if 'share' in opts:s=share(s)
    (here/(name+'.asm')).write_text(s,newline='\n')
    command(nasm,'-f','win32','-I'+ff.as_posix()+'/','-P',ff/'config.asm','-DPREFIX','-DHAVE_CPUNOP=0',name+'.asm','-o',name+'.o')
if __name__=='__main__':
    for name in sys.argv[1:]:
        make(name)
        print('built',name,flush=True)
