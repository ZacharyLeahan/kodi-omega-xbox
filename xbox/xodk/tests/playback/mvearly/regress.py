# SPDX-License-Identifier: LGPL-2.1-or-later
"""Build host n9.1 stock, disabled and early prefetch variants, compare complete frame traces."""
from pathlib import Path
import csv,hashlib,subprocess as sp,sys,os,re
from make_mv import modes
from trace import vlc,host,out,here,windows,movies
obj=Path(os.environ['MV_OBJS']).resolve(strict=True)
short=Path(os.environ['MV_SHORT']).resolve(strict=True)
ff=Path(os.environ['FFMPEG_REF']).resolve(strict=True)
def build():
    host.here=vlc
    for label in ['ref','stock',*modes]:
        codec=host.host/'libavcodec/mpeg4videodec.c' if label=='ref' else short if label in ('stock','off') else obj/('mv-'+label+'.c')
        motion=host.host/'libavcodec/mpegvideo_motion.c' if label in ('ref','stock') else obj/'mv-off.c'
        host.link(label,codec,[str(motion)])
        print('native',label,flush=True)
def run(mode,file,start,end):
    p=sp.run([out/(mode+'.exe'),file,str(start*1000),str((end-start)*1000),'sha'],cwd=out,capture_output=True,creationflags=getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0))
    if p.returncode:raise RuntimeError((mode,file,p.returncode,p.stderr))
    h=hashlib.sha256(p.stdout.replace(b'\r\n',b'\n')).hexdigest()
    return p.stderr.strip().decode(),h,len(p.stdout.splitlines())
def check():
    cases=[]
    for fix in csv.DictReader((vlc/'fixtures.csv').read_text().splitlines()):
        cases.append((Path(os.environ['MV_FIXTURES'])/(fix['fixture']+'.mp4'),0,3,int(fix['frames']),fix['sha256']))
    for c,start,end in windows:
        path,=list(movies.glob(c+'*Q3.mp4'))
        cases.append((path,start,end,(end-start)*(30 if c=='B' else 24),None))
    refname='matches.csv'
    with (out/refname).open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('file start end frames yuv_sha256 pts_type_adler_sha256 variants'.split())
        for path,start,end,count,digest in cases:
            raw=run('ref',path,start,end)
            assert raw[-1]==count,raw
            sha=raw[0].split('sha=')[-1]
            if digest and digest!=sha:raise RuntimeError((path,digest,sha))
            variants=['stock',*modes]
            for variant in variants:
                if run(variant,path,start,end)!=raw:raise RuntimeError((path,start,end,variant))
            print(path.name,start,end,count,'MATCH',flush=True)
            writer.writerow([path.name,start,end,count,sha,raw[1],'+'.join(variants)])
            f.flush()
if __name__=='__main__':
    if 'build' in sys.argv:build()
    if 'check' in sys.argv:check()
