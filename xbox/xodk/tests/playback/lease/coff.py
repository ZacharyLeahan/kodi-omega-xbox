# SPDX-License-Identifier: GPL-2.0-or-later
"""Build isolated replacement objects against an existing paired XODK Release stage."""
import argparse, csv, hashlib, os, re, shlex, shutil, struct, subprocess
from pathlib import Path
from stage import patch

kit=Path(__file__).resolve().parent
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def code(p):
    b=p.read_bytes()
    assert b[:2]==b'\x4c\x01'
    sections=[]
    for i in range(struct.unpack_from('<H',b,2)[0]):
        n,offset,mask=struct.unpack_from('<II12xI',b,36+i*40)
        if mask&32 and n:
            sections.append(b[offset:offset+n])
    assert sections
    return hashlib.sha256(b''.join(sections)).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--adapter-only',action='store_true')
    for field in ('stage','ninja','sdk','source','cglm','llvm','out','rsp'):
        ap.add_argument('--'+field,type=Path,required=field not in ('stage','ninja','rsp'))
    a=ap.parse_args()
    if not __debug__: ap.error("keep Python assertions enabled")
    if not a.adapter_only and not all((a.stage,a.rsp,a.ninja)):
        ap.error("provide --stage, --rsp and --ninja or use --adapter-only")
    for line in (kit/'source.sha256').read_text().splitlines():
        want,name=line.split('  ',1)
        raw=(a.source/name).read_bytes().replace(b'\r\n',b'\n')
        if hashlib.sha256(raw).hexdigest()!=want:
            raise ValueError(f"Check pinned SDK source {name}")
    home=a.out.resolve()
    if a.stage and home.is_relative_to(a.stage.resolve()): ap.error('use an independent output directory')
    home.mkdir(parents=True,exist_ok=False)
    os.environ.update(TMP=str(home),TEMP=str(home),TMPDIR=str(home))
    assert digest(a.sdk/'lib/libxodk.a')=='53289d2e7bc3aced71d969d1be7cbb7740b08b1fca5da4409aa4cf0ac82450ed'
    def run(name,*args):
        exe=a.llvm.resolve()/(name+('.exe' if os.name=='nt' else ''))
        return subprocess.check_output([exe,*args],cwd=home,text=True,errors='replace')
    def compiled(p):
        return {x.split()[-1] for x in run('llvm-nm','--defined-only','-g',p).splitlines() if ' T ' in x}
    def undefined(p):
        return {x.split()[-1] for x in run('llvm-nm','--undefined-only',p).splitlines() if x.strip()}
    flags='--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls -U__MINGW32__ -U__MINGW64__ -fms-extensions -ffunction-sections -fdata-sections -gdwarf-4 -nostdlibinc -nostdinc++ -DXODK=1 -D_XBOX=1 -std=gnu++23 -O2 -gline-tables-only -DCGLM_ALL_UNALIGNED -DGL_GLEXT_PROTOTYPES'.split()
    for sub in ('include/stdlib/c++/v1','include','include/stdlib','include/stdlib/c'):
        flags+=['-isystem',a.sdk.resolve()/sub]
    adapter=home/'retire.o'
    run('clang++',*flags,'-I',a.source.resolve(),'-I',a.cglm.resolve()/'include','-c',kit/'retire.cpp','-o',adapter)
    assert '_XboxRetireVideoPlanes' in compiled(adapter)
    print('retire.o',digest(adapter),flush=True)
    print('imports',sorted(undefined(adapter)),flush=True)
    lib=a.sdk.resolve()/'lib/libxodk.a'
    exports={x.split()[-1] for x in run('llvm-nm','-g','--defined-only',lib).splitlines() if x.strip()}
    assert not (undefined(adapter)-exports)
    if a.adapter_only: return
    ninja=a.ninja.read_text()
    lines=a.rsp.read_text().splitlines()
    assert any(l.endswith('/bind.o') for l in lines)
    assert a.stage.resolve()!=home and not home.is_relative_to(a.stage.resolve())
    rows=[]
    def compile_one(folder,stem,label,expect_same):
        fname=stem+'.cpp'
        path,=folder.rglob(fname)
        oldref,=(Path(s) for s in lines if re.search('/'+re.escape(fname)+r'[0-9a-f]+\.obj$',s))
        block,=re.findall(r'(?ms)^build [^:\n]+/'+re.escape(fname)+r'.obj: (CXX_COMPILER__xbmc[^\n]*_Release [^\n]+\n.*?)\n\n',ninja)
        old=Path(block.splitlines()[0].split(' || ')[0].split()[-1].replace('$:',':'))
        assert old.is_file()
        flags=['-I'+str(folder/'xbmc'),'-I'+str(folder),'-I'+str(old.parent)]
        if stem=='XboxMP4': flags+=['-DOMEGA_YOUTUBE_TRACE']
        for field in ('DEFINES','INCLUDES','FLAGS'):
            val=block.split('  '+field+' = ')[1].splitlines()[0]
            flags+=shlex.split(val.replace('\\','/') if field=='INCLUDES' else val)
        assert {'-march=pentium3','-DXODK=1','-O2'}<=set(flags)
        obj=home/(label+'.obj')
        run('clang++',*flags,'-c',path,'-o',obj)
        same=code(obj)==code(oldref)
        added=undefined(obj)-undefined(oldref)
        dropped=compiled(oldref)-compiled(obj)
        print(label,'identical code',same,'added imports',sorted(added),'dropped',sorted(dropped)[:3],flush=True)
        if expect_same:
            assert same and not added and not dropped
        else:
            assert not dropped and added<={'_XboxRetireVideoPlanes'}
        rows.append(dict(name=obj.name,sha256=digest(obj),code=code(obj),ref=oldref.name,identical_code=same))
    for label,variants in [('control',(False,True)),('retire',(True,True)),('original',None),('bare',(True,False))]:
        folder=home/label
        shutil.copytree(a.stage,folder,dirs_exist_ok=True)
        if variants:patch(folder,*variants)
        compile_one(folder,'XboxMP4',label,not variants)
        if label=='retire':
            for unit in ('XboxMpeg2','NXDKPlayer','Application'):
                compile_one(folder,unit,unit,True)
    with (home/'manifest.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]))
        w.writeheader()
        w.writerows(rows)

if __name__=='__main__':main()
