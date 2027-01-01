# SPDX-License-Identifier: LGPL-2.1-or-later
"""Trace progressive MPEG-4 motion using the verified signed-prefix + n9.1 host kit."""
from pathlib import Path
import sys,os,subprocess as sp,hashlib
here=Path(__file__).resolve().parent
out=Path(os.environ['MV_OUT']).resolve()
out.mkdir(exist_ok=True,parents=True)
vlc=Path(os.environ['MV_VLC']).resolve()
os.environ['MOVIE_TEST_OUT']=str(out)
sys.path.insert(0,str(vlc))
import host
host.here=out
host.deps.remove('mpegvideo_motion')
movies=Path(os.environ['MV_MOVIES']).resolve()
windows=(('B',586,605),('S',829,848),('B',35,40),('B',79,84),('B',424,429),('B',433,438),('S',198,203),('S',384,389),('S',711,716),('T',468,473),('T',593,612))
def trace():
    src=(host.host/'libavcodec/mpegvideo_motion.c').read_text()
    i=src.index('void ff_mpv_motion(')
    src=src[:i]+(here/'trace.inc').read_text()+'\n'+src[i:]
    src=src.replace('    prefetch_motion(s, ref_picture, dir);','    mv_log(s, dir);\n    prefetch_motion(s, ref_picture, dir);')
    (out/'motion_trace.c').write_text(src)
    src=(vlc/'decode.c').read_text()
    i=src.index('            uint32_t hash=1;')
    j=src.index('        }\n        av_frame_unref(frame);',i)
    src=(src[:i]+src[j:]).replace('int main(int argc,char **argv) {','extern int mv_active,mv_frame;extern void mv_report(void);int main(int argc,char **argv) {')
    src=src.replace('            if(avcodec_send_packet','''            const int64_t ts=av_rescale_q(pkt->pts,stream->time_base,AV_TIME_BASE_Q);
            mv_active=(input>=0 && ts>=start && ts<limit);
            mv_frame++;
            if(avcodec_send_packet''').replace('    return frames==0?9:0;','    mv_report();return frames==0?9:0;')
    (out/'decode.c').write_text(src)
    old=Path(os.environ['MV_SHORT'])
    assert hashlib.sha256(old.read_bytes()).hexdigest()=='224f50ed9e603e5c28950c59b89def46f85dd24a6c71bd6a533953301b5cc2ad'
    host.link('meter',old,[str(out/'motion_trace.c')])
def run(windows):
    for c,start,end in windows:
        name=c+str(start)
        f,=list(movies.glob(c+'*Q3.mp4'))
        x=sp.run([out/'meter.exe',f,str(start*1000),str((end-start)*1000)],env={**os.environ,'MV_CAPTURE':str(out/(name+'.rec'))},capture_output=True,text=True,cwd=out,creationflags=getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0))
        print(name,x.returncode,x.stderr.strip(),flush=True)
        x.check_returncode()
        (out/(name+'.log')).write_text(x.stderr)
if __name__=='__main__':
    if 'build' in sys.argv:trace()
    run(windows if 'all' in sys.argv else windows[:1])
