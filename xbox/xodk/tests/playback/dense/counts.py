# SPDX-License-Identifier: GPL-2.0-or-later
"""Count executed i686 instructions in the isolated texture reader, excluding bridge and harness."""
from pathlib import Path
import argparse,csv,os,re,struct,subprocess
from collections import Counter,defaultdict
from bisect import bisect_right
import unicorn as uc
import unicorn.x86_const as x86
import capstone as cs

def count(exe,blocks):
    b=exe.read_bytes()
    u32=lambda i:struct.unpack_from("<I",b,i)[0]
    pe=u32(60)
    base=u32(pe+24+28)
    off=pe+24+struct.unpack_from("<H",b,pe+20)[0]
    image=uc.Uc(uc.UC_ARCH_X86,uc.UC_MODE_32)
    image.ctl_set_cpu_model(x86.UC_CPU_X86_PENTIUM3)
    image.reg_write(x86.UC_X86_REG_CR4,image.reg_read(x86.UC_X86_REG_CR4)|512)
    engine=cs.Cs(cs.CS_ARCH_X86,cs.CS_MODE_32)
    engine.detail=True
    for i in range(struct.unpack_from("<H",b,pe+6)[0]):
        header=off+i*40
        name=b[header:header+8].rstrip(b"\0")
        if name not in (b".text",b".rdata",b".data"):continue
        size,rva,length,raw=struct.unpack_from("<IIII",b,header+8)
        addr=base+rva
        image.mem_map(addr,(size+4095)&~4095)
        if length:image.mem_write(addr,b[raw:raw+min(length,size)])
        if name==b".text":
            start=addr
            code=b[raw:raw+size]
    names={};calls={}
    nrec=None
    llvm=Path(os.environ["LLVM_BIN"])
    for line in subprocess.check_output([llvm/"llvm-nm.exe","-n",exe],text=True).splitlines():
        m=re.fullmatch(r"(\w+) R _nrec",line)
        if m:nrec=struct.unpack("<I",image.mem_read(int(m[1],16),4))[0]
        m=re.fullmatch(r"(\w+) [Tt] (_\w+)",line)
        if m:
            num=int(m[1],16)
            symbol=m[2]
            names[num]=symbol
            if symbol.startswith("_core_") and not symbol.endswith(("_kernel","_init")):
                calls[num]=symbol[6:]
    if not nrec or not 0<=blocks<=nrec<=4096:raise ValueError(("Unexpected count",nrec))
    if not blocks:blocks=nrec
    if len(calls)!=8:raise ValueError("Expected all eight readers")
    positions=sorted(names)
    entries=Counter()
    profile=Counter()
    first=min(calls)
    stats=defaultdict(Counter)
    def observe(u,addr,length,user):
        if addr in calls:
            tag=calls[addr]
            if entries[tag]>=blocks:
                u.emu_stop()
                return
            entries[tag]+=1
        profile[addr,length]+=1
    image.hook_add(uc.UC_HOOK_BLOCK,observe,begin=first,end=start+len(code)-1)
    ret=0x4000000
    image.mem_map(ret,0x100000)
    image.reg_write(x86.UC_X86_REG_ESP,ret+0xff00c)
    image.mem_write(ret+0xff00c,struct.pack("<I",ret))
    image.emu_start(base+u32(pe+40),ret,timeout=120000000)
    if len(entries)!=len(calls) or any(x!=blocks for x in entries.values()):raise ValueError(("Incomplete",entries))
    if nrec==blocks and (image.reg_read(x86.UC_X86_REG_EIP)!=ret or image.reg_read(x86.UC_X86_REG_EAX)!=19):
        raise ValueError("Unexpected replay completion")
    for (addr,length),freq in profile.items():
        symbol=names[positions[bisect_right(positions,addr)-1]]
        if not symbol.startswith("_core_") or symbol.endswith("_init"):continue
        tag=symbol[6:].removesuffix("_kernel")
        acc=stats[tag]
        consumed=0
        for insn in engine.disasm(code[addr-start:addr-start+length],addr):
            size,op,args=insn.size,insn.mnemonic,insn.op_str
            consumed+=size
            acc["instructions"]+=freq
            acc["bytes"]+=size*freq
            if op=="nop":acc["nops"]+=freq
            if op in ("push","pop"):acc["pushpop"]+=freq
            if op=="call":acc["calls"]+=freq
            if op.startswith("j") and op!="jmp":acc["conditional"]+=freq
            if op in ("shl","shr","shld","shrd","sar") and args.endswith(", cl"):acc["var_shift"]+=freq
            if op=="bswap":acc["bswap"]+=freq
            if "[" in args and op not in ("lea","nop"):
                if "[esp" in args:acc["esp_mem"]+=freq
                for operand in insn.operands:
                    if operand.type!=cs.x86.X86_OP_MEM:continue
                    if operand.access&cs.CS_AC_READ:acc["reads"]+=freq
                    if operand.access&cs.CS_AC_WRITE:acc["writes"]+=freq
                    if not operand.access:raise ValueError(("Unknown memory access",op,args))
        if consumed!=length:raise ValueError(("Unparsed instruction",addr))
    return blocks,stats

p=argparse.ArgumentParser()
p.add_argument("inputs",type=Path,nargs="+")
p.add_argument("--blocks",type=int,default=0,help="0 measures every captured block")
p.add_argument("--out",type=Path,required=True)
a=p.parse_args()
with a.out.open("x",newline="") as f:
    w=csv.writer(f,lineterminator="\n")
    cols=["instructions","bytes","conditional","var_shift","bswap","esp_mem","reads","writes","pushpop","calls","nops"]
    w.writerow(["file","arm","blocks",*cols])
    for path in a.inputs:
        n,stats=count(path,a.blocks)
        for key,counts in stats.items():
            print(path.stem,key,counts["instructions"],counts["reads"],flush=True)
            w.writerow([path.stem,key,n,*(counts[k] for k in cols)])
        f.flush()
