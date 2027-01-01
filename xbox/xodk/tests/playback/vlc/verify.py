# SPDX-License-Identifier: LGPL-2.1-or-later
"""Build and compare decoded host frames from two FFmpeg n9.1 MPEG-4 readers."""
import argparse,os,sys,csv,subprocess,hashlib
from pathlib import Path
import build
here=Path(__file__).resolve().parent
asm_modes=('hot','twin','wide','hotall')
def host_build(ff,out,variant):
    os.environ['MOVIE_TEST_OUT']=str(out)
    os.environ['FFMPEG_HOST']=str(ff)
    raw=build.generate(ff,out,variant).read_text()
    import host
    if variant in asm_modes:
        import pipe,amd64
        pipe.test(variant.removesuffix('all'))
        raw=amd64.adapt(raw)
    if not (out/'ref.exe').is_file():
        host.link('ref',ff/'libavcodec/mpeg4videodec.c')
    variant_c=out/(variant+'_test.c')
    variant_c.write_text(raw+'\n'+(here/'codebook.inc').read_text(),newline='\n')
    bits=11 if variant=='clean11' else 10
    flags=['-DOMEGA_CHECK_VLC','-DOMEGA_MIN_BITS='+str(bits)]
    if variant=='wide':flags+=['-DOMEGA_WIDE']
    if variant=='dual':flags+=['-DOMEGA_DUAL']
    host.link(variant,variant_c,flags)

def run(exe,movie,start,length,out):
    folder=out/exe.stem
    folder.mkdir(exist_ok=True,parents=True)
    name=movie.stem+'-'+str(start)+'-'+str(length)
    log=folder/(name+'.log')
    table=folder/(name+'.csv')
    with table.open('wb') as stream:
        p=subprocess.run([exe,movie,str(start),str(length),'hash'],stdout=stream,stderr=subprocess.PIPE)
    log.write_bytes(p.stderr)
    if p.returncode or b'sha=' not in p.stderr:raise RuntimeError((exe,p.returncode,p.stderr[:500]))
    return p.stderr.strip(),table.read_bytes()

def compare(out,movies,variant,start,length):
    for movie in movies:
        ref=run(out/'ref.exe',movie,start,length,out)
        got=run(out/(variant+'.exe'),movie,start,length,out)
        if ref!=got:raise ValueError((movie,variant,ref[0],got[0]))
        print('PASS',movie.name,variant,got[0].decode(),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ffmpeg',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('movies',nargs='+',type=Path)
    p.add_argument('--variant',choices=list(build.manifest),default='vlc')
    p.add_argument('--start-ms',type=int,default=0)
    p.add_argument('--length-ms',type=int,default=2000)
    p.add_argument('--full',action='store_true')
    p.add_argument('--reuse',action='store_true',help='Only for identical host flags and sources')
    args=p.parse_args()
    ff,out=args.ffmpeg.resolve(strict=True),args.out.resolve()
    if not args.reuse:host_build(ff,out,args.variant)
    compare(out,args.movies,args.variant,args.start_ms,10000000 if args.full else args.length_ms)
