# SPDX-License-Identifier: LGPL-2.1-or-later
"""Check generated MPEG-4 cases against the unmodified host decoder."""
from pathlib import Path
import argparse,csv,hashlib,subprocess,sys
from verify import run
cases=[
    ('q01',1,[]),
    ('q31',31,[]),
    ('all-I',3,['-g','1']),
    ('bframes',7,['-bf','2']),
    ('partitioned',9,['-data_partitioning','1']),
    ('mpeg_quant',5,['-mpeg_quant','1']),
    ('qpel_bframes',4,['-bf','2','-flags','+qpel+mv4']),
    ('interlaced',8,['-flags','+ildct+ilme','-alternate_scan','1']),
    ('ac_prediction',3,['-flags','+aic+mv4']),
]
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--ffmpeg',default='ffmpeg')
    p.add_argument('--variant',nargs='+',default=['vlc'])
    args=p.parse_args()
    out=args.out.resolve(strict=True)
    fixtures=out/'synthetic'
    fixtures.mkdir(exist_ok=True)
    w=csv.writer(sys.stdout,lineterminator='\n')
    w.writerow(['fixture','quant','frames','sha256','variants'])
    for name,q,extra in cases:
        file=fixtures/(name+'.mp4')
        subprocess.run([args.ffmpeg,'-hide_banner','-nostdin','-loglevel','error','-f','lavfi','-i',
                        'testsrc2=size=320x180:rate=30:duration=2','-an','-c:v','mpeg4',
                        '-threads','1','-pix_fmt','yuv420p','-q:v',str(q),*extra,'-y',file],check=True)
        ref=run(out/'ref.exe',file,0,3000,out)
        if len(ref[1].splitlines())!=60:raise RuntimeError((name,ref[0]))
        for variant in args.variant:
            got=run(out/(variant+'.exe'),file,0,3000,out)
            if got!=ref:raise RuntimeError((name,variant,got[0],ref[0]))
        w.writerow([name,q,60,ref[0].decode().split('sha=')[-1],'+'.join(args.variant)])
        sys.stdout.flush()
