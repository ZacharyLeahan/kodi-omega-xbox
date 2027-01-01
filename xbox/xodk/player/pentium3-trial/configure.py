# SPDX-License-Identifier: LGPL-2.1-or-later
from pathlib import Path
import sys,subprocess as sp,re,os
base=Path(__file__).resolve().parent
os.chdir(base)
root=Path(os.environ["FFMPEG_REF"]).resolve()
sdk=Path(os.environ["XODK_SDK"]).resolve()
llvm=Path(os.environ["LLVM_BIN"]).resolve()
asm=Path(os.environ["NASM_EXE"]).resolve()
args='--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls -U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc -DXODK=1 -D_XBOX=1 -D_ISOC11_SOURCE -D_FILE_OFFSET_BITS=64 -D_LARGEFILE_SOURCE -D_XOPEN_SOURCE=600 -std=c17 -U__STRICT_ANSI__ -fomit-frame-pointer -O3 -fno-math-errno -fno-signed-zeros -mstack-alignment=16 -gline-tables-only -DHAVE_AV_CONFIG_H -DBUILDING_avcodec'.split()
for d in ['include','include/stdlib','include/stdlib/c']:args+=['-isystem',sdk/d]
args+=['-I',root,'-I',root/'libavcodec','-I',root/'compat/stdbit']
def compile(file,out,extra=[]):
 sp.run([llvm/'clang.exe',*args,*extra,'-c',file,'-o',out],check=True)
def nasm(file):
 sp.run([asm,'-f','win32','-I./','-I'+root.as_posix()+'/','-P',root/'config.asm','-DPREFIX','-DHAVE_CPUNOP=0','src/'+file+'.asm','-o',file+'.o'],check=True)
if __name__=='__main__':
 p=Path('libavutil/x86/x86util.asm')
 p.parent.mkdir(parents=True,exist_ok=True)
 p.with_name('x86inc.asm').write_text(Path('src/x86inc.asm').read_text())
 p.write_text(Path('src/x86util.asm').read_text().replace('private_prefix ff','private_prefix ult'))
 for f in ('fpel','h264_qpel_8bit','h264_chromamc','h264_idct','h264_deblock'):
  nasm(f)
