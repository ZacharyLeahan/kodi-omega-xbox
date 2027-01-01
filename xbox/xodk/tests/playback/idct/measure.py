# SPDX-License-Identifier: LGPL-2.1-or-later
import os,sys,re,subprocess
from pathlib import Path
here=Path(__file__).parent.resolve()
prior=Path(os.environ['VLC_TEST']).resolve()
os.environ['MOVIE_TEST_OUT']=str(here/'host')
sys.path.insert(0,str(prior))
import host
host.here=here
v=Path(os.environ['FFMPEG_REF'])/'libavcodec/x86'
p=(v/'idctdsp_init.c').read_text().split('simple_mmx_permutation[64] = {')[1].split('};')[0]
assert len(re.findall(r'0x[0-9A-Fa-f]{2}',p))==64
src=(host.host/'libavcodec/idctdsp.c').read_text()
i=src.index('av_cold void ff_idctdsp_init')
j=src.index('\n}',i)
src=src[:i]+(here/'spy.inc').read_text().replace('__PERM__',p)+src[i:j]+'''
    if(avctx->codec_id==AV_CODEC_ID_MPEG4 && c->idct_add!=spy_add) {
        if(memcmp(c->idct_permutation,natural,64)!=0)abort();
        if(c->idct_add!=ff_simple_idct_add_int16_8bit || c->idct_put!=ff_simple_idct_put_int16_8bit)abort();
        c->idct_add=spy_add;
        c->idct_put=spy_put;
    }'''+src[j:]
(host.out/'idctdsp.c').write_text(src)
s=(prior/'decode.c').read_text()
i=s.index('            uint32_t hash=1;')
j=s.index('        }\n        av_frame_unref(frame);',i)
s=(s[:i]+s[j:]).replace('int main(int argc,char **argv) {','extern int active;extern void report(void);int main(int argc,char **argv) {')
s=s.replace('            if(avcodec_send_packet','''            const int64_t ts=av_rescale_q(pkt->pts,stream->time_base,AV_TIME_BASE_Q);
            active=(input>=0 && ts>=start && ts<limit);
            if(avcodec_send_packet''').replace('    return frames==0?9:0;','    report();return frames==0?9:0;')
(here/'decode.c').write_text(s)
if 'build' in sys.argv:
    host.link('meter',host.host/'libavcodec/mpeg4videodec.c',[str(host.out/'idctdsp.c')])
if 'test' in sys.argv:
    for c,start,duration in [('B',586000,19000),('B',35000,5000),('B',424000,14000),('S',829000,19000),('S',198000,5000),('T',468000,5000)]:
        name=c+str(start)
        f,=list((Path(os.environ['MOVIE_FIXTURES']).resolve()).glob(c+'*Q3.mp4'))
        x=subprocess.run([host.out/'meter.exe',f,str(start),str(duration)],env={**os.environ,'CAPTURE':str(here/(name+'.raw'))},capture_output=True,text=True,cwd=here)
        print(name,x.returncode,x.stderr,x.stdout,flush=True)
        x.check_returncode()
        (here/(name+'.csv')).write_text(x.stdout)
