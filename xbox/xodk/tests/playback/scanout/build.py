# SPDX-License-Identifier: MIT
"""Build a private XODK interrupt object for scanout measurement, never edit the SDK."""
from pathlib import Path
import argparse
import hashlib
import os
import re
import struct
import subprocess

HERE = Path(__file__).resolve().parent
SDK_SHA = '53289d2e7bc3aced71d969d1be7cbb7740b08b1fca5da4409aa4cf0ac82450ed'
SOURCE_SHA = 'f00b62ab9e48cf099ffddc9be20e31b87df1a19cc9938a61cb97f6264b4dbb4c'

def check(value, reason):
    if not value:
        raise SystemExit(reason)

def sha(p):
    with p.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def text_sections(data):
    # i386 COFF. Compare individual functions including the target symbols of
    # their relocations. Packaging paths, debug info and symbol indices differ.
    machine,n,_,table,count,extra,_ = struct.unpack_from('<HHIIIHH', data)
    check(machine==0x14c and not extra, 'Expected i386 COFF')
    strings = data[table+18*count:]
    def name(raw):
        if raw.startswith(b'/'):
            i = int(raw[1:].rstrip(b'\0'))
        elif raw[:4] == b'\0'*4:
            i = struct.unpack_from('<I',raw,4)[0]
        else:
            return raw.rstrip(b'\0')
        return strings[i:].split(b'\0',1)[0]
    out = {}
    for i in range(n):
        tag,_,_,size,pos,rel,_,num,_,flags = struct.unpack_from('<8s6I2HI',data,20+40*i)
        if (flags & 32) and size:
            key = name(tag).decode()
            check(key not in out, 'Duplicate code section')
            targets = []
            for j in range(num):
                where, index, kind = struct.unpack_from('<IIH',data,rel+10*j)
                off = table+index*18
                targets.append((where,kind,name(data[off:off+8])))
            out[key] = (data[pos:pos+size],targets)
    return out

def instrument(text):
    def once(src, old, new):
        check(src.count(old)==1, 'Unrecognized SDK hook site')
        return src.replace(old,new)
    ns = 'namespace xodk::graphics::gpu {\n'
    text = once(text,ns,ns+'\n#include "observe.inc"\n')
    old = ('        if (driver.queuedReady[slot] == 1)\n'
           '            Register32(PCRTC_START) = driver.framebuffers[driver.queuedIndex[slot]] & PHYSICAL_ADDRESS_MASK;')
    text = once(text,old,old.replace('== 1)\n','== 1) {\n')+'\n            OmegaSelected(slot);\n        }')
    # Preserve stock LLVM's four inlined copies of the handler. Instrumentation
    # otherwise changes the optimiser's inline decision in the wait loops.
    text = once(text,'void HandleVerticalBlank()\n',
                '__attribute__((always_inline)) void HandleVerticalBlank()\n')
    count = '        driver.framesShown = driver.framesShown + 1;'
    return once(text,count,count+'\n        OmegaConsumed(slot);')

def run(out, *args):
    result = subprocess.run(args, cwd=out, capture_output=True,
                            env=dict(os.environ, TMP=str(out), TEMP=str(out), TMPDIR=str(out)))
    if result.returncode:
        raise SystemExit(result.stderr.decode(errors='replace') or 'Command failed')
    return result.stdout

def build(out):
    sdk, source, tools = [Path(os.environ[k]).resolve(strict=True)
                         for k in ('XODK_SDK','XODK_SOURCE','LLVM_BIN')]
    def tool(name):
        return tools/(name+('.exe' if os.name=='nt' else ''))
    lib = sdk/'lib/libxodk.a'
    path = source/'src/graphics/gpu/interrupts.cpp'
    check(sha(lib)==SDK_SHA, 'Expected the pinned XODK v0.1.16-BETA Windows library')
    original = path.read_text(encoding='utf-8')
    check(hashlib.sha256(original.encode()).hexdigest()==SOURCE_SHA,
          'Unexpected interrupts.cpp after LF normalization')
    stock = text_sections(run(out, tool('llvm-ar'),'p',lib,'interrupts.cpp.o'))
    check(len(stock)==10,'Unexpected packaged interrupts object')
    flags = """
      --target=i686-pc-windows-gnu -march=pentium3 -femulated-tls -fno-auto-import
      -U__MINGW32__ -U__MINGW64__ -nostdinc++ -nostdlibinc -DXODK=1 -D_XBOX=1
      -D_LIBCXXABI_DISABLE_VISIBILITY_ANNOTATIONS -D_LIBUNWIND_DISABLE_VISIBILITY_ANNOTATIONS
      -O2 -g -gdwarf-4 -ffunction-sections -fdata-sections -std=gnu++23
    """.split()
    for folder in (sdk/'include/stdlib/c++/v1',sdk/'include',source/'src/runtime/win32/include',
                   sdk/'include/stdlib',sdk/'include/stdlib/c'):
        flags.extend(['-isystem', folder])
    flags += ['-I',source/'src','-I',HERE]
    for folder, label in ((source,'xodk'),(sdk,'sdk'),(HERE,'scanout'),(out,'out')):
        flags.append('-ffile-prefix-map='+str(folder)+'='+label)
    run(out,tool('clang++'),*flags,'-c',path,'-o','baseline.o')
    base = text_sections((out/'baseline.o').read_bytes())
    check(base==stock,'Compiler did not reproduce all 10 packaged functions and relocations')
    print('PASS packaged XODK control, 10/10 functions and target relocations')
    (out/'observed.cpp').write_text(instrument(original),encoding='utf-8',newline='\n')
    run(out,tool('clang++'),*flags,'-c','observed.cpp','-o','candidate.o')
    candidate = out/'candidate.o'
    modified = text_sections(candidate.read_bytes())
    added = modified.keys()-base.keys()
    check(len(added)==2 and all(any(n in k for k in added)
          for n in ['omega_next_frame','omega_frame_vblank']), f'Unexpected new functions {added}')
    changed = [k for k in base if base[k]!=modified.get(k)]
    # Only the ISR and functions containing a copy of the original vertical
    # blank code may change. The latter all contain a RecordVerticalBlank call.
    allowed = {k for k,(_,relocs) in base.items() if 'ServiceInterrupt' in k or
               any(b'RecordVerticalBlank' in s for _,_,s in relocs)}
    check(len(allowed)==6 and set(changed)==allowed, f'Unexpected changes {changed}')
    for name in changed:
        orig, prior = stock[name]
        body, after = modified[name]
        # All external calls and their order must be unchanged.
        calls = lambda seq: [symbol for _,kind,symbol in seq if kind==0x14]
        check(calls(prior)==calls(after),'An interrupt gained or lost a function call')
        print(name, len(orig),'->',len(body),'bytes. Unchanged external calls')
    listing = run(out,tool('llvm-objdump'),'-dr','--x86-asm-syntax=intel',candidate).decode()
    check(not re.search(r'\b(?:x?mm[0-7]|lock|xadd|cmpxchg)\b',listing),'New vector or locking instructions')
    (out/'observed.disasm').write_text(listing,encoding='utf-8')
    final = out/'interrupts.o'
    candidate.replace(final)
    print('PASS 4/10 unchanged, ISR and 5 VBlank bodies instrumented. Object SHA-256',sha(final))

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--test',action='store_true',help='only run the host state test')
    parser.add_argument('--cxx',default=os.environ.get('CXX','g++'))
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    if args.test:
        exe = out/('check.exe' if os.name=='nt' else 'check')
        run(out,args.cxx,'-std=c++17','-Wall','-Wextra','-O2',HERE/'check.cpp','-o',exe)
        print(run(out,exe).decode().strip())
    else:
        build(out)
