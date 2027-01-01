# SPDX-License-Identifier: LGPL-2.1-or-later
from configure import *
compile(root/'libavcodec/h264qpel.c','refq2.obj',['-mno-stack-arg-probe','-Dff_h264qpel_init_x86=no_qpel'])
compile(root/'libavcodec/h264chroma.c','refc.obj',['-Dff_h264chroma_init_x86=no_chroma'])
compile('validate.c','test.obj',['-fno-builtin'])
objs='test.obj refq2.obj refc.obj legacy.o fpel.o h264_chromamc.o h264_qpel_8bit.o'.split()
sp.run([llvm/'lld-link.exe','/out:test.exe','/entry:entry','/nodefaultlib','/machine:x86','/subsystem:console','/safeseh:no',*objs],check=True)
a=sp.run([base/'test.exe'])
print("result",a.returncode)
if a.returncode!=19: raise RuntimeError("32-bit comparison failed")
print('24576 qpel + 98304 chroma block checks passed')
