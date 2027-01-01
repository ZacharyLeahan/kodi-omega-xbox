# SPDX-License-Identifier: LGPL-2.1-or-later
import argparse, os, re, struct, subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
llvm=Path(os.environ["LLVM_BIN"])
def run(*args):
    return subprocess.check_output([llvm/(args[0]+".exe"),*args[1:]],text=True)
def code(path):
    data=path.read_bytes()
    size,off=struct.unpack_from("<II",data,36)
    fn=int(re.search(r"^([0-9a-f]+) t _dense_run$",run("llvm-nm","-n",path),re.M).group(1),16)
    asm=run("llvm-objdump","-d","--no-show-raw-insn",path)
    end=min(int(x,16) for x in re.findall(r"^\s*([\da-f]+):\s+ret[l]?\s*$",asm,re.M) if int(x,16)>fn)
    if end>=size or data[off+end]!=0xc3:raise ValueError(path)
    return data[off+fn:off+end+1]
p=argparse.ArgumentParser()
p.add_argument("work",type=Path)
a=p.parse_args()
out=a.work.resolve()
for long,mode in enumerate(("dense10","dense13")):
    obj=out/(mode+"-test.o")
    exe=obj.with_suffix(".exe")
    run("clang","--target=i686-pc-windows-gnu","-march=pentium3","-mstackrealign","-fno-builtin","-nostdlibinc",
        "-O3","-std=c17",f"-DDENSE_LONG={long}","-c",HERE/"kernel.c","-o",obj)
    target=code(out/(mode+".o"))
    if target!=code(obj):raise ValueError("Function bytes differ")
    run("lld-link","/out:"+str(exe),"/entry:verify","/machine:x86","/nodefaultlib","/subsystem:console","/safeseh:no",obj)
    result=subprocess.run([exe],timeout=240).returncode
    if result!=19:raise ValueError((mode,result))
    print("PASS",mode,len(target),"bytes, 2,621,440 guarded runs")
