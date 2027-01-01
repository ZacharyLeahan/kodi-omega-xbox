# SPDX-License-Identifier: BSD-3-Clause
"""Build and compare small, independent Xbox COFF checksum alternatives locally."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import statistics
import struct
import subprocess as sp

HERE=Path(__file__).resolve().parent
SDK="53289d2e7bc3aced71d969d1be7cbb7740b08b1fca5da4409aa4cf0ac82450ed"
STOCK="bc2b1f1a22f89df223f4f02a45bcbc38c2be4913dabbb2787a9ced1d9b6379f3"
MEMBER="inet_chksum.c.o"
CFLAGS="""--target=i686-pc-windows-gnu -march=pentium3 -femulated-tls -fno-auto-import
-U__MINGW32__ -U__MINGW64__ -DXODK=1 -D_XBOX=1 -D_LIBCXXABI_DISABLE_VISIBILITY_ANNOTATIONS
-D_LIBUNWIND_DISABLE_VISIBILITY_ANNOTATIONS -O2 -g -gdwarf-4 -ffunction-sections
-fdata-sections -std=gnu17 -Wno-parentheses-equality""".split()


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify_source(src):
    for line in (HERE/'source.sha256').read_text().splitlines():
        want,name=line.split("  ",1)
        data=(src/name).read_bytes().replace(b"\r\n",b"\n")
        if hashlib.sha256(data).hexdigest()!=want:
            raise ValueError(f"Check SDK source revision at {name}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('llvm','sdk','source','out'):
        parser.add_argument('--'+name,required=True,type=Path)
    a=parser.parse_args()
    if not __debug__ or os.name!='nt':
        parser.error("Use Windows with Python assertions enabled for i686 host tests")
    llvm,src,sdk,home=[p.resolve() for p in (a.llvm,a.source,a.sdk,a.out)]
    repo=sdk/'lib/libxodk.a'
    assert digest(repo)==SDK
    verify_source(src)
    assert not any(home.is_relative_to(p) for p in (src,sdk,llvm,HERE))
    home.mkdir(parents=True,exist_ok=False)
    os.chdir(home)
    os.environ.update(TMP=str(home),TEMP=str(home),TMPDIR=str(home))
    flags=CFLAGS+['-nostdlibinc','-I',src/'src',
                  '-ffile-prefix-map='+str(src)+'=.',
                  '-ffile-prefix-map='+str(HERE)+'=omega-rx']
    for site in (sdk/'include',src/'src/runtime/win32/include',src/'src/network/lwip_port/include',
                 src/'third_party/lwip/src/include',sdk/'include/stdlib',sdk/'include/stdlib/c'):
        flags+=['-isystem',site]
    source=src/'third_party/lwip/src/core/inet_chksum.c'
    def run(tool,*args):
        return sp.check_output([llvm/(tool+'.exe'),*args],timeout=45)
    def symbols(p,which):
        return sorted(run('llvm-nm','-g',which,'--format=just-symbols',p).decode().splitlines())
    def disasm(p):
        out=run('llvm-objdump','-dr',p)
        return out[out.index(b'Disassembly of section'):]
    run('llvm-ar','x',repo,MEMBER)
    assert digest(MEMBER)==STOCK
    run('clang',*flags,'-c',source,'-o','control.o')
    assert disasm(MEMBER)==disasm('control.o'),"source control differs from SDK"
    available=symbols(MEMBER,'--defined-only')
    imports=symbols(MEMBER,'--undefined-only')
    assert imports==['_lwip_htons'] and len(available)==9
    Path('rename.txt').write_text(''.join(f'{n} _stock{n}\n' for n in available),newline='\n')
    run('llvm-objcopy','--redefine-syms=rename.txt',MEMBER,'reference.obj')
    Path('host.def').write_text('LIBRARY KERNEL32.dll\nEXPORTS\n  WriteFile@20\n  GetStdHandle@4\n  VirtualAlloc@16\n  VirtualProtect@16\n')
    run('llvm-dlltool','-m','i386','-d','host.def','-k','-l','host.lib')
    run('clang',*flags,'-mstackrealign','-fno-builtin','-c',HERE/'check.c','-o','check.obj')
    manifest={'sdk':SDK,'member':STOCK,'control_match':True,'exports':available,
              'imports':imports,'clang':run('clang','--version').decode().splitlines()[0],
              'cases':['contiguous','edge_subset','chains','validation','timing_accumulator'],'results':{}}
    for name,args in [('hint',['-include',HERE/'payload.h']),
                      ('bare',['-include',HERE/'payload.h','-DOMEGA_RX_NO_HINT=1']),
                      ('ref3',['-DLWIP_CHKSUM_ALGORITHM=3'])]:
        obj=name+'.o'
        run('clang',*flags,*args,'-c',source,'-o',obj)
        assert symbols(obj,'--defined-only')==available
        assert symbols(obj,'--undefined-only')==imports
        assembly=disasm(obj)
        assert (b'prefetcht0' in assembly)==(name=='hint')
        assert not any(reg in assembly for reg in (b'%mm',b'%xmm',b'%ymm'))
        if name!='ref3':
            assert assembly.count(b'IMAGE_REL_I386_REL32\t_omega_rx_payload')==4
        Path(name+'.asm').write_bytes(assembly)
        exe=name+'-check.exe'
        run('lld-link','/out:'+exe,'/entry:checkloop','/machine:x86','/nodefaultlib',
            '/subsystem:console','/safeseh:no','check.obj','reference.obj','host.lib',obj)
        p=sp.run([home/exe],capture_output=True,timeout=30,creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS)
        if p.returncode!=19:
            raise RuntimeError(f'{name} test failed at code {p.returncode}')
        counts=struct.unpack('<5I',p.stdout[:20])
        assert counts[:4]==(70034,20850,2239,1501)
        pairs=list(struct.iter_unpack('<II',p.stdout[20:]))
        assert len(pairs)==13
        ratio=round(statistics.median(x/y for x,y in pairs),3)
        manifest['results'][name]=dict(sha256=digest(obj),
            disassembly=hashlib.sha256(assembly).hexdigest(),counts=counts,
            host_ticks=pairs,host_ratio=ratio)
        print('PASS',name,counts,'host ratio',ratio)
    Path('manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__=='__main__':
    main()
