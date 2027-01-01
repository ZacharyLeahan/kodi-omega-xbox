# SPDX-License-Identifier: GPL-2.0-or-later
"""Replay n9.1 decoder reference and destination footprints, host-only."""
import csv
from pathlib import Path
import make as m


def build():
    src=Path('host_mb.c').read_text()
    start=src.index('static av_always_inline void xbox_prefetch_mb')
    end=src.index('static av_always_inline void prefetch_motion',start)
    src=src[:start]+'''extern void xb_old(const uint8_t *,const uint8_t *,const uint8_t *,int,int,int,int);
#define xbox_prefetch_mb(y,u,v,x,sy,sc) xb_old(y,u,v,x,sy,sc,0)
'''+src[end:]
    key='    const int luma_xy = (mx & 3) + ((my & 3) << 2);'
    src=m.rep(src,key,key+'''
    extern void xb_prediction(const uint8_t *,const uint8_t *,const uint8_t *,int,int,int,int,int);
    xb_prediction(pic->data[0],pic->data[1],pic->data[2],mx,my,square,delta,height);''')
    src=src.replace('#include "h264_mb_template.c"','#include "model_template.c"')
    assert 'model_template.c' in src
    Path('model_mb.c').write_text(src)
    key='xbox_prefetch_mb(dest_y, dest_cb, dest_cr, mb_x, sl->linesize, sl->uvlinesize);'
    template=m.rep(Path('h264_mb_template.c').read_text(),key,
                   'xb_old(dest_y, dest_cb, dest_cr, mb_x, sl->linesize, sl->uvlinesize, 1);')
    Path('model_template.c').write_text(template)
    harness=Path('host.c').read_text()
    Path('model_main.c').write_text(m.rep(harness,'#ifdef EARLY_STATS','    extern void xb_dump(void); xb_dump();\n#ifdef EARLY_STATS'))
    h=m.HOST
    flags=['gcc','-std=gnu17','-O3','-DPIC','-DHAVE_AV_CONFIG_H','-DBUILDING_avcodec','-I',h,
           '-I',h/'libavcodec','-I',h/'compat/stdbit']
    m.run(*flags,'-DEARLY_AUDIT','-c','early.c','-o','model_early.o')
    m.run(*flags,'-c','model_mb.c','-o','model_mb.o')
    m.run('gcc','-std=gnu17','-O3','-I',h,'-c','model_main.c','-o','model_main.o')
    m.run('gcc','-std=gnu17','-O3','-c',m.HERE/'model.c','-o','model.o')
    m.run('g++','-std=c++17','-O2','-I',h,'-I',m.CONTROL/'obj/hoststub','-I',m.CONTROL,
          m.LAY/'decoder.cpp','model_main.o','model_early.o','model_mb.o','model.o',
          'host-host_entropy.o','host-cavlc.o',h/'libavformat/libavformat.a',
          h/'libavcodec/libavcodec.a',h/'libavutil/libavutil.a','-lm','-latomic',
          '-lole32','-luser32','-lbcrypt','-o','model.exe')


def simulate(clips,count):
    m.env['FAST_MODE']='1'
    with Path('footprint.csv').open('w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(['source','frames','mask','yuv_sha256']+
                        [k+'_'+v for k in ['read','write','old','early','dest'] for v in ['requests','cold','used']])
        for clip in clips:
            stock=m.run(m.W/'stock.exe',clip,str(count),'0','1').splitlines()[0].split(',')[-1]
            for mask in range(6):
                out=m.run(m.W/'model.exe',clip,str(count),str(mask),'1').splitlines()
                assert out[0].split(',')[-1]==stock
                row=list(map(int,out[1].strip(',').split(',')))
                assert len(row)==15
                print(clip.stem,mask,'read misses',row[1],'fills',sum(row[1::3]),
                      'early',row[9:12],'old',row[6:9],flush=True)
                writer.writerow([clip.stem,count,mask,stock,*row])
                f.flush()
