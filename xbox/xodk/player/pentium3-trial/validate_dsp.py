# SPDX-License-Identifier: LGPL-2.1-or-later
from configure import *
compile(root/'libavcodec/h264dsp.c','refd.obj',['-Dff_h264dsp_init_x86=no_dsp'])
compile(root/'libavcodec/h264idct.c','refi.obj',[])
compile('validate_dsp.c','testd.obj',['-fno-builtin'])
objs='testd.obj refq2.obj refc.obj refd.obj refi.obj legacy.o fpel.o h264_chromamc.o h264_qpel_8bit.o dsp.o h264_idct.o h264_deblock.o'.split()
sp.run([llvm/'lld-link.exe','/out:testd.exe','/entry:entry','/nodefaultlib','/machine:x86','/subsystem:console','/safeseh:no',*objs],check=True)
a=sp.run([base/'testd.exe'])
print("result",a.returncode)
if a.returncode!=19: raise RuntimeError("32-bit comparison failed")
print('4096 IDCT and 4096 deblock block checks passed')
