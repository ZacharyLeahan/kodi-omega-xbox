# SPDX-License-Identifier: LGPL-2.1-or-later
from build import *
import struct,statistics as st,hashlib
os.chdir(here)
raw=sorted(here.glob('*.raw'))
assert len(raw)==6
def symbols(o):
    return sp.check_output(['llvm-nm','-g','--defined-only','--format=just-symbols',o],text=True).splitlines()
ref=x/'xbox_idct.o'
def prepare():
    Path('rename.txt').write_text(''.join(f'{n} _prior{n}\n' for n in symbols(ref)),newline='\n')
    command('llvm-objcopy','--redefine-syms=rename.txt',ref,'control.obj')
    Path('host.def').write_text('LIBRARY KERNEL32.dll\nEXPORTS\n  WriteFile@20\n  GetStdHandle@4\n')
    command('llvm-dlltool','-m','i386','-d','host.def','-k','-l','host.lib')
    offsets=[0]
    for p in raw:
        assert p.stat().st_size%196==0
        offsets.append(offsets[-1]+p.stat().st_size//196)
    Path('ranges.h').write_text('#define RANGES '+str(len(raw))+'\nstatic const int ranges[]={'+','.join(map(str,offsets))+'};\n')
    Path('samples.asm').write_text('section .rdata align=16\nglobal _samples\n_samples:\n'+''.join(f'incbin "{p.name}"\n' for p in raw))
    command(nasm,'-f','win32','samples.asm','-o','samples.obj')
    command('clang','--target=i686-pc-windows-gnu','-march=pentium3','-mstackrealign','-fno-builtin','-nostdlibinc','-O3','-std=c17','-c','compare.c','-o','test.obj')
    print('synthetic',262144,'movie blocks',offsets[-1],'reference sha256',hashlib.sha256(ref.read_bytes()).hexdigest(),flush=True)
def run(n):
    obj=n+'.o'
    assert sorted(symbols(ref))==sorted(symbols(obj))
    exe=here/(n+'-verify.exe')
    command('lld-link','/out:'+str(exe),'/entry:checkloop','/machine:x86','/nodefaultlib','/subsystem:console','/safeseh:no','test.obj','control.obj','host.lib','samples.obj',obj)
    p=sp.run([exe],capture_output=True,creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS)
    if p.returncode!=19:raise RuntimeError((n,p.returncode))
    print('PASS',n,flush=True)
    (here/(n+'.ticks')).write_bytes(p.stdout)
    assert len(p.stdout)==len(raw)*3*13*8
    timing=struct.iter_unpack('<II',p.stdout)
    for path in raw:
        speed=[]
        for j in range(3):
            pairs=[next(timing) for _ in range(13)]
            speed.append(round(st.median(x/y for x,y in pairs),3))
        print(path.stem,speed,flush=True)
if __name__=='__main__':
    for n in sys.argv[1:]:
        if n=='prepare':prepare()
        else:run(n)
