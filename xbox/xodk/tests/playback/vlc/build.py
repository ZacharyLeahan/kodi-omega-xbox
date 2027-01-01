# SPDX-License-Identifier: LGPL-2.1-or-later
"""Reproduce an optional n9.1 MPEG-4 Simple Profile decoder object."""
import argparse,hashlib,json,os,shlex,subprocess,sys
from pathlib import Path
here=Path(__file__).resolve().parent
manifest=json.loads((here/'variants.json').read_text())
source_id='5159fd9af46601b724f30cf9fa8f8c9eba4b5ef62bebebc5ea94556945e2e12c'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def derive(source,variant):
    if variant in ('vlc','long'):
        import vlc
        return vlc.derive(source,'short' if variant=='vlc' else variant)
    if variant in ('hot','twin','wide'):
        import pipe
        return pipe.newtext(source,variant)
    if variant in ('hotall',):
        import intra
        return intra.allblocks(source,variant)
    if variant.startswith('clean'):
        import clean
        return clean.clean(source,variant)
    if variant in ('dual','packed13'):
        import variants
        return variants.extend(source,variant)
    import compact
    return compact.optimize(source,variant)

def generate(ff,out,variant):
    if out.is_relative_to(ff) or out == here:
        raise ValueError('Use a separate build directory')
    source=(ff/'libavcodec/mpeg4videodec.c').read_text()
    if hashlib.sha256(source.encode()).hexdigest()!=source_id:raise ValueError('Expected FFmpeg n9.1 mpeg4videodec.c')
    out.mkdir(exist_ok=True,parents=True)
    spec=manifest[variant]
    p=out/spec['source']
    p.write_text(derive(source,variant),newline='\n')
    if sha(p)!=spec['sha256_c']:raise ValueError('Generated source digest differs')
    print('source',variant,sha(p))
    return p

def build(ff,out,variant,require_identity=True):
    p=generate(ff,out,variant)
    sdk=Path(os.environ['XODK_SDK']).resolve(strict=True)
    llvm=Path(os.environ['LLVM_BIN']).resolve(strict=True)
    config=dict(line.split('=',1) for line in (ff/'ffbuild/config.mak').read_text().splitlines() if '=' in line)
    args='--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls -U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc'.split()
    for d in ('include','include/stdlib','include/stdlib/c'):args+=['-isystem',sdk/d]
    args+=['-DXODK=1','-D_XBOX=1','-I'+ff.as_posix(),'-I'+ff.as_posix()+'/libavcodec']
    for name in ('CPPFLAGS','CFLAGS'):
        args+=shlex.split(config[name].replace('$(SRC_PATH)',ff.as_posix()))
    obj=out/(variant+'.o')
    subprocess.run([llvm/'clang.exe',*args,'-DHAVE_AV_CONFIG_H','-c',p.name,'-o',obj.name],cwd=out,check=True)
    def symbols(path,kind):
        return set(subprocess.check_output([llvm/'llvm-nm.exe','-g',kind,'--format=just-symbols',path],text=True).split())
    for kind in ('--defined-only','--undefined-only'):
        got=symbols(obj,kind)
        expected=symbols(ff/'libavcodec/mpeg4videodec.o',kind)
        if got!=expected:raise ValueError(f'{kind} symbols differ {got ^ expected}')
        if kind=='--defined-only' and ('_ff_mpeg4_decoder' not in got or len(got)!=35):raise ValueError('Unexpected export set')
    digest=sha(obj)
    print('COFF',obj.name,digest)
    if digest!=manifest[variant]['sha256_coff']:
        if require_identity:raise ValueError('Object digest differs. Check compiler and SDK flags.')
        print('Compiler output differs from the reference object. Re-establish identity before measuring.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ffmpeg',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--variant',choices=list(manifest),default='vlc')
    p.add_argument('--allow-new-compiler',action='store_true')
    args=p.parse_args()
    build(args.ffmpeg.resolve(strict=True),args.out.resolve(),args.variant,not args.allow_new_compiler)
