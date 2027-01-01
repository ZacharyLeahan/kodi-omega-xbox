# SPDX-License-Identifier: LGPL-2.1-or-later
"""Measure the mix of MPEG-4 run/level symbols in a disposable native decoder."""
from pathlib import Path
import argparse,os,subprocess,csv,sys
import build

def meter(text):
    def change(old,new):
        nonlocal text
        if text.count(old)!=1:raise ValueError(old)
        text=text.replace(old,new)
    key='static inline int mpeg4_decode_block('
    change(key,'uint64_t count[2048];\n'+key)
    key='    int level, i, last, run, qmul, qadd, pred;'
    change(key,key+'''
    count[!!intra]++;
    count[2+(!intra && !coded)] += !intra;
    if (!intra && !ctx->mpeg_quant && (unsigned)h->c.qscale < 32)
        count[100+h->c.qscale]++;
''')
    key='            GET_RL_VLC(level, run, re, &h->gb, rl_vlc, TEX_VLC_BITS, 2, 0);'
    change(key,'''            unsigned meter_start = re_index;
'''+key+'''
            count[10+!!intra]++;
            if (!level) count[12+!!intra]++;
            else if (re_index - meter_start > 9) count[14+!!intra]++;
            else count[16+!!intra]++;
''')
    key='                    if (cache & 0x80000000) {'
    change(key,'''                    count[20+!!intra*3+((cache & 0x80000000)?((cache & 0x40000000)?2:1):0)]++;
'''+key)
    key='end:\n    /* per-MB end of slice check */'
    change(key,'''end:
    count[30]++;
    if (h->c.mb_intra) count[31]++;
    else if (h->c.mv_type==MV_TYPE_16X16)
        count[32+(h->c.mv[0][0][0]&1)+2*(h->c.mv[0][0][1]&1)]++;
    else count[36]++;
    if (h->c.mb_skipped) count[37]++;
    if (h->c.pict_type==AV_PICTURE_TYPE_B) count[38]++;
    /* per-MB end of slice check */''')
    return text

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ffmpeg',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('movie',type=Path)
    p.add_argument('--start-ms',type=int,default=598000)
    p.add_argument('--length-ms',type=int,default=2000)
    args=p.parse_args()
    ff,out=args.ffmpeg.resolve(strict=True),args.out.resolve()
    os.environ['FFMPEG_HOST']=str(ff)
    os.environ['MOVIE_TEST_OUT']=str(out)
    import host
    build.generate(ff,out,'vlc')
    src=out/'meter.c'
    src.write_text(meter((ff/'libavcodec/mpeg4videodec.c').read_text()),newline='\n')
    host.link('meter',src,['-DSTATS'])
    raw=subprocess.run([out/'meter.exe',args.movie,str(args.start_ms),str(args.length_ms),'hash'],
                       capture_output=True,check=True,text=True)
    lines=raw.stderr.splitlines()
    print(lines[0])
    data=dict(tuple(map(int,line.split(','))) for line in lines[1:])
    result=[
        ('blocks_inter',0),('blocks_intra',1),('empty_inter',3),
        ('symbols_inter',10),('symbols_intra',11),('escape_inter',12),('escape_intra',13),
        ('long_inter',14),('long_intra',15),('short_inter',16),('short_intra',17),
        ('escape1_inter',20),('escape2_inter',21),('escape3_inter',22),
        ('escape1_intra',23),('escape2_intra',24),('escape3_intra',25),
        ('macroblocks',30),('intra',31),('use_integer',32),('horizontal',33),
        ('vertical',34),('diagonal',35),('other_prediction',36),('skipped',37),('B',38)]
    result.extend((f'inter_q_{q}',100+q) for q in range(32) if data.get(100+q))
    with (out/'meter.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['metric','count'])
        writer.writerows((name,data.get(index,0)) for name,index in result)
