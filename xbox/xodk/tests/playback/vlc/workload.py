# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rank the native decoder's actual MPEG-4 coefficient and residual workloads."""
from pathlib import Path
import argparse,sys,csv,subprocess,os,hashlib
from collections import Counter
def derive(text):
    i=text.index('            uint32_t hash=1;')
    j=text.index('        }\n        av_frame_unref(frame);',i)
    body='''            printf("%lld,%d",(long long)pts,(int)frame->pict_type);
            for (int i=0; i<39; ++i)printf(",%llu",(unsigned long long)count[i]);
            fputc('\\n',stdout);
            memset(count,0,sizeof(count));
'''
    return text[:i]+body+text[j:]

def run(ff,out,movies):
    os.environ['FFMPEG_HOST']=str(ff)
    os.environ['MOVIE_TEST_OUT']=str(out)
    if out.is_relative_to(ff):raise RuntimeError('Separate output folder required')
    import host,meter
    src=out/'meter.c'
    src.write_text(meter.meter((ff/'libavcodec/mpeg4videodec.c').read_text()),newline='\n')
    (out/'decode.c').write_text(derive((host.here/'decode.c').read_text()),newline='\n')
    host.here=out
    host.link('texture',src,['-DSTATS'])
    rows=[]
    for p in movies:
        dest=out/(p.stem+'.texture.csv')
        with dest.open('wb') as f:
            result=subprocess.run([out/'texture.exe',p,'0','10000000'],stdout=f,stderr=subprocess.PIPE,check=True)
        seq=[list(map(int,r)) for r in csv.reader(dest.open())]
        rate=30 if '-30-' in p.name else 24
        if any(abs(i*1e6-row[0]*rate)>rate for i,row in enumerate(seq)):raise ValueError(p)
        if any(row[1] not in (1,2) for row in seq):raise ValueError('Current meter expects non-reordered I/P pictures')
        dims=p.stem.split('-')[-3].split('x')
        mb=((int(dims[0])+15)//16)*((int(dims[1])+15)//16)
        if any(row[32]!=mb for row in seq):raise ValueError('Decoder frame association failed')
        sums=[(0,)*7]
        for pts,kind,*c in seq:
            current=(c[10]+c[11], c[0]-c[3]+c[1], c[12]+c[13], c[32], c[33], c[34], c[35])
            sums.append(tuple(a+b for a,b in zip(sums[-1],current)))
        for seconds in [1,5,19]:
            width=seconds*rate
            for metric,slot in [('coefficients',0),('residuals',1)]:
                i=max(range(len(sums)-width),key=lambda i:sums[i+width][slot]-sums[i][slot])
                values=[round((a-b)/seconds,1) for a,b in zip(sums[i+width],sums[i])]
                rows.append([p.name,len(seq),rate,seconds,metric,i,round(i/rate,3),round((i+width)/rate,3),*values])
        print(p.name,result.stderr.decode().strip().splitlines()[0],rows[-2][6:10],flush=True)
        with (out/'workload.csv').open('w',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow('movie frames fps window_s max_by first_index start_s end_s coefficients_s blocks_s escape_s integer_s horizontal_s vertical_s diagonal_s'.split())
            w.writerows(rows)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ffmpeg',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('movies',nargs='+',type=Path)
    args=p.parse_args()
    run(args.ffmpeg.resolve(strict=True),args.out.resolve(),args.movies)
