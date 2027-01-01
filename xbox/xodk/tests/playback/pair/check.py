# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare a patched host n9.1 macroblock implementation against the stock archive."""
from pathlib import Path
import argparse,csv,os,sys,subprocess

def prepare(host,layout,variant,folder,weight):
    folder.mkdir(exist_ok=True,parents=True)
    src=(layout/'decode.c').read_text()
    a=src.index('    decode(argv[1],count,0,')
    src=src[:a]+'''    decode(argv[1],count,atoi(argv[4]),NULL,result);
#ifdef PAIR_STATS
    extern unsigned pair_count[3], pair_area[3];
    for(int i=0;i<3;i++)printf("%u,%u\\n",pair_count[i],pair_area[i]);
#endif
    return 0;
}
'''
    src=src.replace('    c->opaque=&t;','''    if (getenv("FAST_MODE")) {
        c->skip_loop_filter=AVDISCARD_ALL;
        c->flags2|=AV_CODEC_FLAG2_FAST;
    }
    c->opaque=&t;''')
    (folder/'host.c').write_text(src)
    def run(*args):
        subprocess.run(args,cwd=folder,check=True)
    flags=['gcc','-std=gnu17','-O3','-DHAVE_AV_CONFIG_H','-DBUILDING_avcodec','-I',host,
           '-I',host/'libavcodec','-I',host/'compat/stdbit']
    for name in ('stock','candidate'):
        options=['-DPAIR_STATS'] if name=='candidate' else []
        run('gcc','-std=gnu17','-O3','-I',host,*options,'-c','host.c','-o',name+'.o')
        extra=[]
        if name=='candidate':
            run(*flags,*options,'-c',folder/'h264_mb.c','-o','mb.o')
            extra=['mb.o']
            if weight:
                run(*flags,'-c',weight.resolve(strict=True)/'h264dsp.c','-o','weight.o')
                extra.append('weight.o')
        run('g++','-std=c++17','-O2','-I',host,'-I',variant/'obj/hoststub','-I',variant,
            layout/'decoder.cpp',name+'.o',*extra,host/'libavformat/libavformat.a',
            host/'libavcodec/libavcodec.a',host/'libavutil/libavutil.a','-lm','-latomic',
            '-lole32','-luser32','-lbcrypt','-o',name+'.exe')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('layout',type=Path)
    p.add_argument('variant',type=Path)
    p.add_argument('count',type=int)
    p.add_argument('clips',nargs='+',type=Path)
    p.add_argument('--mode',type=int,default=1,choices=[0,1,2,3])
    p.add_argument('--weight',type=Path,help='folder containing the generated weighted MMX source')
    p.add_argument('--fast',action='store_true')
    p.add_argument('--reuse',action='store_true')
    args=p.parse_args()
    out=args.folder.resolve(strict=True)
    if not args.reuse:
        prepare(Path(os.environ['FFMPEG_HOST']).resolve(strict=True),
                args.layout.resolve(strict=True),args.variant.resolve(strict=True),out,args.weight)
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow('clip frames fast mode sha256 fallback fallback_pixels list1 list1_pixels list0 list0_pixels'.split())
    env=dict(os.environ)
    env.pop('FAST_MODE',None)
    if args.fast:env['FAST_MODE']='1'
    for clip in args.clips:
        expected=None
        for name in ('stock','candidate'):
            res=subprocess.run([out/(name+'.exe'),clip.resolve(strict=True),str(args.count),'-',str(args.mode)],
                               cwd=out,env=env,text=True,capture_output=True)
            if res.returncode:
                raise RuntimeError(f'{res.returncode} {res.stderr}')
            rows=res.stdout.strip().splitlines()
            sig=rows[0].split(',')[-1]
            assert len(sig)==64
            if expected is None:expected=sig
            else:
                assert len(rows)==4 and sig==expected,(clip,sig,expected)
                values=[int(z) for row in rows[1:] for z in row.split(',')]
                writer.writerow([clip.stem,args.count,int(args.fast),args.mode,sig,*values])
                sys.stdout.flush()
