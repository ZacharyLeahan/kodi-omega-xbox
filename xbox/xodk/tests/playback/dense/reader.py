# SPDX-License-Identifier: GPL-2.0-or-later
"""Re-evaluate the exact COFF readers on private block captures."""
from pathlib import Path
import argparse, os, re, subprocess, shlex, struct, hashlib, csv, statistics, json

HERE=Path(__file__).resolve().parent
TOOLS=Path(os.environ["LLVM_BIN"])
FF=Path(os.environ["FFMPEG_REF"]).resolve()
PINS=json.loads((HERE/"hashes.json").read_text())


def stage(inputs,out):
    # Only exact known objects and captures may enter this native harness.
    for source in inputs:
        data=source.read_bytes()
        if hashlib.sha256(data).hexdigest()!=PINS.get(source.name):
            raise ValueError(("Unknown input",source.name))
        with (out/source.name).open("xb") as f:
            f.write(data)


def run(name,*args,cwd=None):
    return subprocess.check_output([TOOLS/(name+".exe"),*args],cwd=cwd,text=True)


def extract(obj,out):
    # All ordinary relative branches target the same routine. Only three
    # relocation types occur, so resolve those explicitly, retaining the
    # original instruction bytes. String constants feed only rejected errors.
    name=obj.stem
    b=obj.read_bytes()
    size,raw=struct.unpack_from("<II",b,36)
    code=b[raw:raw+size]
    labels={}
    for line in run("llvm-nm","-n",obj).splitlines():
        m=re.fullmatch(r"([a-f0-9]{8}) [tT] (.*)",line)
        if m: labels[m[2]]=int(m[1],16)
    jumps=[]
    for line in run("llvm-objdump","-r","-j",".text",obj).splitlines():
        m=re.fullmatch(r"(\w+) (IMAGE_REL_I386_\w+)\s+(.*)",line.strip())
        if m: jumps.append((int(m[1],16),m[2],m[3]))
    asm=[]
    direct="_dense_fallback" in labels or "_stock_inter" in labels
    methods=[("", "_stock_inter" if name=="stock" else "_xbox_inter_block"),
             ("_kernel","_dense_fallback" if direct else "_dense_run")]
    if name=="densepair":
        methods.append(("_init","_xbox_init_vlc"))
    for suffix,fn in methods:
        if suffix and fn not in labels:continue
        start=labels[fn]
        end=min([len(code)]+[p for p in labels.values() if p>start])
        outname=name+suffix
        (out/(outname+".raw")).write_bytes(code[start:end])
        asm.extend([".p2align 4",".globl _core_"+outname,"_core_"+outname+":"])
        ptr=start
        relocs=[]
        for pos,kind,target in jumps:
            if not (start<=pos<end):continue
            if pos>ptr:asm.append(f'.incbin "{outname}.raw",{ptr-start},{pos-ptr}')
            if (kind,target)==("IMAGE_REL_I386_DIR32",".refptr._ff_h263_rl_inter"):
                entry=".LONG L_book"
            elif (kind,target)==("IMAGE_REL_I386_DIR32","_xbox_vlc") and suffix=="_init":
                delta=struct.unpack_from("<I",code,pos)[0]
                entry=f".LONG _dense_rows + {delta}"
            elif (kind,target)==("IMAGE_REL_I386_DIR32",".rdata"):
                entry=".LONG L_message"
            elif (kind,target)==("IMAGE_REL_I386_REL32","_av_log"):
                entry=".LONG _report_error - . - 4"
            elif kind=="IMAGE_REL_I386_REL32" and target in ("_dense_run","_dense_fallback"):
                entry=".LONG _core_"+name+"_kernel - . - 4"
            else:raise ValueError((kind,target))
            asm.append(entry.replace(".LONG",".long"))
            relocs.append(pos-start)
            ptr=pos+4
        if ptr<end:asm.append(f'.incbin "{outname}.raw",{ptr-start},{end-ptr}')
        (out/(outname+".offsets")).write_text("\n".join(str(x) for x in relocs))
        if not suffix and len(relocs)<(1 if direct else 3):raise ValueError("Check relocations")
    if direct:
        asm.extend([".p2align 4",".globl _call_"+name,"_call_"+name+":","jmp _core_"+name])
        return asm
    # cdecl bridge to Clang's two register internal calling convention.
    asm.extend([".p2align 4",".globl _call_"+name,"_call_"+name+":",
        "movl 4(%esp),%ecx","movl 8(%esp),%edx",
        "pushl 16(%esp)","pushl 16(%esp)","call _core_"+name,"addl $8,%esp","ret"])
    return asm


def compile(out,objects):
    names=[obj.stem for obj in objects]
    asm=[".text"]
    for obj in objects:asm.extend(extract(obj,out))
    asm.extend([".section .rdata,\"dr\"",".p2align 4","L_book:",".long _ff_h263_rl_inter",
                "L_message:",".byte 0",".p2align 4",".globl _books","_books:",
                '.incbin "levels.privatebook"'])
    (out/"core.S").write_text("\n".join(asm)+"\n")
    lines=["typedef int (*Reader)(Mpeg4DecContext*,int16_t*,int,const uint32_t*);",
           f"enum {{ N_ARMS={len(names)} }};"]
    for name in names:
        lines.append(f"extern int call_{name}(Mpeg4DecContext*,int16_t*,int,const uint32_t*);")
    lines.append("static const Reader arms[N_ARMS]={"+",".join("call_"+name for name in names)+"};")
    lines.append("static const unsigned dense[N_ARMS]={"+",".join(str(int(name.startswith("dense"))) for name in names)+"};")
    (out/"arms.h").write_text("\n".join(lines)+"\n")
    (out/"entry.h").write_text("\n".join(
        f"int bench_{name}(void); int bench_{name}(void){{return (int)timed({i});}}" for i,name in enumerate(names))+"\n")
    cfg=dict(line.split("=",1) for line in (FF/"ffbuild/config.mak").read_text().splitlines() if "=" in line)
    sdk=Path(os.environ["XODK_SDK"]).resolve()
    args=("--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls "
          "-U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc").split()
    for d in ("include","include/stdlib","include/stdlib/c"):args+=["-isystem",sdk/d]
    args+=["-DXODK=1","-D_XBOX=1","-I"+FF.as_posix(),"-I"+FF.as_posix()+"/libavcodec","-I."]
    for flag in ("CPPFLAGS","CFLAGS"):
        args+=shlex.split(cfg[flag].replace("$(SRC_PATH)",FF.as_posix()))
    run("clang",*args,"-DHAVE_AV_CONFIG_H","-fno-builtin","-c",HERE/"reader.c","-o","reader.o",cwd=out)
    run("clang","--target=i686-pc-windows-gnu","-c","core.S","-o","core.o",cwd=out)


def link(out,tape,entry):
    n,rem=divmod(tape.stat().st_size-7728,404)
    if rem or not 0<n<=4096:raise ValueError("Invalid record length")
    src=".section .rdata,\"dr\"\n.globl _nrec\n_nrec:\n.long "+str(n)+"\n.p2align 5\n.globl _tape\n_tape:\n.incbin \""+tape.name+"\"\n"
    if n<4096:src+=f".zero {404*(4096-n)}\n"
    srcfile=out/(tape.stem+".S")
    if not srcfile.is_file():
        srcfile.write_text(src)
        run("clang","--target=i686-pc-windows-gnu","-c",srcfile.name,"-o",tape.stem+".o",cwd=out)
    exe=out/(tape.stem+"-"+entry+".exe")
    run("lld-link","/machine:x86","/entry:"+entry,"/subsystem:console","/nodefaultlib","/debug:dwarf",
        "/safeseh:no","/out:"+exe.name,"reader.o","core.o",tape.stem+".o",cwd=out)
    return exe


def verify(out,exe):
    image=exe.read_bytes()
    pe=struct.unpack_from("<I",image,60)[0]
    base=struct.unpack_from("<I",image,pe+24+28)[0]
    section=pe+24+struct.unpack_from("<H",image,pe+20)[0]
    n,rva,_,raw=struct.unpack_from("<IIII",image,section+8)
    if image[section:section+5]!=b".text":raise ValueError("Unexpected image layout")
    pending={p.stem for p in out.glob("*.raw")}
    for line in run("llvm-nm","-n",exe).splitlines():
        m=re.fullmatch(r"([\da-f]{8}) T _core_(\w+)",line)
        if not m:continue
        name=m[2]
        pending.remove(name)
        at=int(m[1],16)-base-rva+raw
        src=(out/(name+".raw")).read_bytes()
        dest=bytearray(image[at:at+len(src)])
        for pos in (out/(name+".offsets")).read_text().splitlines():
            i=int(pos)
            dest[i:i+4]=src[i:i+4]
        if dest!=src:raise ValueError(("Instruction mismatch",name))
    if pending:raise ValueError(("Missing routines",sorted(pending)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--capture",type=Path,required=True)
    p.add_argument("--book",type=Path,required=True)
    p.add_argument("--objects",type=Path,nargs="+",required=True)
    p.add_argument("--time",type=int,default=0)
    args=p.parse_args()
    out=args.out.resolve()
    out.mkdir(exist_ok=False)
    if [obj.name for obj in args.objects]!=[name for name in PINS if name.endswith(".o")]:
        raise ValueError("Pass all eight objects in manifest order")
    if args.book.name!="levels.privatebook":raise ValueError("Expected levels.privatebook")
    captures=[args.capture/name for name in PINS if name.endswith(".private")]
    if len(captures)!=9:raise ValueError("Missing film fixture")
    stage([args.book,*args.objects,*captures],out)
    objs=[out/obj.name for obj in args.objects]
    compile(out,objs)
    gate=link(out,out/"B3.private","exercise")
    verify(out,gate)
    result=subprocess.run([gate],timeout=240).returncode
    if result!=19:raise ValueError(("i686 tables and boundaries",result))
    print("PASS 32 quantizer rows and directed cases",flush=True)
    with (out/"times.csv").open("x",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["source","variant","match","median_tsc","minimum","maximum"])
        for t in sorted(out.glob("*.private")):
            exe=link(out,t,"verify")
            verify(out,exe)
            r=subprocess.run([exe],timeout=45).returncode
            if r!=19:raise ValueError(("i686 parity",t,r))
            print("PASS",t.stem,(t.stat().st_size-7728)//404,"blocks",flush=True)
            if not args.time or not t.stem.endswith("3"):continue
            variants={o.stem:link(out,t,"bench_"+o.stem) for o in objs}
            for image in variants.values():verify(out,image)
            times={k:[] for k in variants}
            for i in range(args.time):
                for name in list(variants)[::1 if not i%2 else -1]:
                    tsc=subprocess.run([variants[name]],timeout=45).returncode
                    if not 0<tsc<2**31:raise ValueError(("Host timing failed",name,tsc))
                    times[name].append(tsc)
            for name,vals in times.items():
                w.writerow([t.stem,name,len(vals),statistics.median(vals),min(vals),max(vals)])
                print(name,statistics.median(vals),flush=True)
            f.flush()
