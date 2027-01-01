# SPDX-License-Identifier: LGPL-2.1-or-later
"""Compile and run standalone i686 tests using actual FFmpeg n9.1 and XODK headers."""
from pathlib import Path
import os,subprocess as sp
from make_mv import here,replace
llvm=Path(os.environ['LLVM_BIN'])
sdk=Path(os.environ['XODK_SDK'])
ff=Path(os.environ['FFMPEG_REF'])
out=Path(os.environ['MV_OUT']).resolve()
objs=Path(os.environ['MV_OBJS'])
out.mkdir(parents=True,exist_ok=True)
flags='--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls -U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc -std=c17 -O3 -ffreestanding -fno-builtin -U__STRICT_ANSI__ -D_ISOC11_SOURCE -D_FILE_OFFSET_BITS=64 -D_LARGEFILE_SOURCE -D_XOPEN_SOURCE=600 -DHAVE_AV_CONFIG_H'.split()
for d in ('include','include/stdlib','include/stdlib/c'):flags+=['-isystem',sdk/d]
flags+=['-DXODK=1','-D_XBOX=1','-I'+ff.as_posix(),'-I'+ff.as_posix()+'/libavcodec','-I'+ff.as_posix()+'/compat/stdbit']
for name in ('frame','luma','full','y'):
    src=(objs/('mv-'+name+'.c')).read_text()
    i=src.index('#define XBOX_MV_CHROMA')
    j=src.index('\nstatic int mpeg4_decode_mb(H263DecContext *const h)\n{',i)
    code=replace((here/'bounds.c').read_text(),'/* MV_FRAGMENT */',src[i:j])
    stem='bound-'+name
    (out/(stem+'.c')).write_text(code,newline='\n')
    mode=int(name in ('frame','luma'))
    sp.run([llvm/'clang.exe',*flags,'-DTEST_FRAME='+str(mode),'-c',stem+'.c','-o',stem+'.obj'],cwd=out,check=True)
    sp.run([llvm/'lld-link.exe','/out:'+stem+'.exe','/entry:checkloop','/machine:x86','/nodefaultlib','/subsystem:console','/safeseh:no',stem+'.obj'],cwd=out,check=True)
    p=sp.run([out/(stem+'.exe')],cwd=out,creationflags=getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0))
    if p.returncode!=19:raise RuntimeError((name,p.returncode))
    print(name,'i686 PASS',4*5*4*193*193+4*36,'geometries and invalid-reference guards')
