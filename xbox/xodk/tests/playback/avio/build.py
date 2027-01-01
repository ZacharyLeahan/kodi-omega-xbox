# SPDX-License-Identifier: LGPL-2.1-or-later
"""Build one scoped n9.1 MOV AVIO experiment without modifying FFmpeg or the SDK."""
from pathlib import Path
import argparse,difflib,os,hashlib,shlex,subprocess
here=Path(__file__).resolve().parent
source_id='d6e9cfb3057e11f791d2430237a13d50089138ed281ffa80749090b61c312b35'

def generate(ff,out):
    src=ff/'libavformat/seek.c'
    text=src.read_text()
    if hashlib.sha256(text.encode()).hexdigest()!=source_id:raise RuntimeError('Expected FFmpeg n9.1 libavformat/seek.c')
    out.mkdir(exist_ok=True,parents=True)
    if not (ff/'libavformat/seek.o').is_file():raise RuntimeError('Build the static FFmpeg tree before running this script')
    key='    if (s->pb->buffer_size < pos_delta) {'
    patch='''    /* Omega experiment. Restrict this policy to the custom seekable
     * read context created by the Xbox player. Preserve the MOV index
     * and the upstream short-seek threshold without reallocating. */
    if ((s->flags & AVFMT_FLAG_CUSTOM_IO) &&
        s->pb->seekable == AVIO_SEEKABLE_NORMAL && !s->pb->write_flag &&
        s->pb->buffer_size == 65536 && s->pb->buffer_size < pos_delta) {
        ctx->short_seek_threshold = FFMAX(ctx->short_seek_threshold, pos_delta/2);
    } else if (s->pb->buffer_size < pos_delta) {'''
    assert text.count(key)==1
    rendered=text.replace(key,patch)
    diff=difflib.unified_diff(text.splitlines(True),rendered.splitlines(True),fromfile='a/libavformat/seek.c',tofile='b/libavformat/seek.c')
    if ''.join(diff)!=(here/'mov-custom-avio.patch').read_text():raise RuntimeError('Patch and replay helper differ')
    (out/'seek.c').write_text(rendered,newline='\n')

def cmd(ff,out,xbox):
    ffroot=ff.as_posix()
    conf=dict(line.split('=',1) for line in (ff/'ffbuild/config.mak').read_text().splitlines() if '=' in line)
    if xbox:
        bin=Path(os.environ['LLVM_BIN']).resolve(strict=True)
        sdk=Path(os.environ['XODK_SDK']).resolve(strict=True)
        flags=[bin/'clang.exe','--target=i686-pc-windows-gnu','-march=pentium3','-mstackrealign','-femulated-tls','-U__MINGW32__','-U__MINGW64__','-U_WIN32','-UWIN32','-nostdlibinc']
        for d in ['include','include/stdlib','include/stdlib/c']:flags+=['-isystem',sdk/d]
        flags+=['-DXODK=1','-D_XBOX=1']
    else:
        flags=[os.environ.get('HOST_CC','gcc')]
    flags+=['-I'+ffroot,'-I'+ffroot+'/libavformat']
    for name in ['CPPFLAGS','CFLAGS']:
        flags+=shlex.split(conf[name].replace('$(SRC_PATH)',ffroot))
    return flags

def target(ff,out):
    obj=out/'seek.o'
    subprocess.run([*cmd(ff,out,True),'-c','seek.c','-o','seek.o'],cwd=out,check=True)
    def syms(p):
        raw=subprocess.check_output([Path(os.environ['LLVM_BIN'])/'llvm-nm.exe','-g','--defined-only',p],text=True)
        return {line.split()[-1] for line in raw.splitlines() if line.strip()}
    defs=syms(obj)
    assert '_ff_configure_buffers_for_index' in defs and defs==syms(ff/'libavformat/seek.o')
    print(f'{len(defs)} target exports, {obj.name} SHA256 {hashlib.sha256(obj.read_bytes()).hexdigest()}')

def host(ff,out):
    flags=cmd(ff,out,False)
    libs=[ff/lib/(lib+'.a') for lib in ('libavformat','libavcodec','libavutil')]
    libs+=['-lm','-latomic']
    if os.name=='nt':libs+=['-lole32','-luser32','-lbcrypt']
    for name,files in [('legacy',[]),('bounded',[out/'seek.c'])]:
        subprocess.run([*flags,here/'trace.c',*files,*libs,'-o',out/(name+'.exe')],check=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ffmpeg',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--host',action='store_true')
    args=p.parse_args()
    ff,out=args.ffmpeg.resolve(strict=True),args.out.resolve()
    if out.is_relative_to(ff):raise RuntimeError('Use a separate output directory')
    generate(ff,out)
    (host if args.host else target)(ff,out)
