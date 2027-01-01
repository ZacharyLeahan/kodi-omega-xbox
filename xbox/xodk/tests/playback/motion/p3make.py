# SPDX-License-Identifier: LGPL-2.1-or-later
"""Compile the original Xbox n9.1 motion experiment from the matching tree."""
from pathlib import Path
import hashlib,sys,os,subprocess
here=Path(__file__).resolve().parent
if __name__=='__main__':
 ff,out=[Path(s).resolve() for s in sys.argv[1:3]]
 assert not out.is_relative_to(ff)
 out.mkdir(parents=True,exist_ok=True)
 sys.path.insert(0,str(here.parent/'avio'))
 from build import cmd
 src=ff/'libavcodec/x86/hpeldsp_init.c'
 llvm=Path(os.environ['LLVM_BIN'])
 flags=cmd(ff,out,True)+['-I'+src.parent.as_posix(),'-I'+src.parent.parent.as_posix(),'-I'+here.as_posix()]
 def symbols(obj):
  return sorted(x.split()[-1] for x in subprocess.check_output([llvm/'llvm-nm.exe','-g',obj],text=True).splitlines() if x.strip())
 for name in ['copy','vert','both']:
  t=src.read_text()
  before='        c->put_pixels_tab[0][1] = xbox_put16_x;'
  assert t.count(before)==1 and t.count('static av_always_inline void xbox_halfpel')==1
  t=t.replace('static av_always_inline void xbox_halfpel','#include "p3motion.h"\nstatic av_always_inline void xbox_halfpel')
  if name!='vert':
   t=t.replace(before,'''        c->put_pixels_tab[0][0] = c->put_no_rnd_pixels_tab[0][0] = p3_put16;
        c->put_pixels_tab[1][0] = c->put_no_rnd_pixels_tab[1][0] = p3_put8;
'''+before)
  if name!='copy':
   for w in (8,16):
    for old,new in [('put','ry'),('floor','fy')]:
     s=f'= xbox_{old}{w}_y;'
     assert t.count(s)==1
     t=t.replace(s,f'= p3_{new}{w};')
  (out/'hpeldsp_init.c').write_text(t,newline='\n')
  obj=out/(name+'.o')
  subprocess.run([*flags,'-Wno-unused-function','-c','hpeldsp_init.c','-o',obj],check=True,cwd=out)
  assert symbols(obj)==symbols(src.with_suffix('.o'))
  asm=subprocess.check_output([llvm/'llvm-objdump.exe','--no-show-raw-insn','-d',obj],text=True)
  (out/(name+'.asm')).write_text(asm)
  print(name,hashlib.sha256(obj.read_bytes()).hexdigest())
