# SPDX-License-Identifier: GPL-2.0-or-later
"""Rebuild inputs from paired diagnostic dumps and local MP4 sample tables."""
import argparse
import bisect
import hashlib
import importlib.util
import struct
import time
from pathlib import Path
from model import Slot, MIB, read, write, bounds

NAMES = {'B3':'Big-Buck-Bunny-1280x720-30-Q3.mp4',
         'S3':'Sintel-1280x546-24-Q3.mp4','T3':'Tears-of-Steel-1280x572-24-Q3.mp4'}


def digest(path):
    # A bounded read rate for a workstation that may also be acquiring video.
    h=hashlib.sha256()
    with path.open('rb') as stream:
        while chunk:=stream.read(1024*1024):
            h.update(chunk)
            time.sleep(.012)
    return h.hexdigest()


def bins(a,b,offsets,fps,step,phase):
    edges=sorted(set([0,len(a)-1]+list(range(phase,len(a),step))))
    rows=[]
    for i,j in zip(edges,edges[1:]):
        target=a[j][1]-a[i][1]
        local=target-(a[j][2]-a[i][2])
        lan=b[j][1]-b[i][1]-(b[j][2]-b[i][2])
        rows.append(Slot(i/fps,j/fps,offsets[j]-offsets[i],target,local,lan))
    return rows


def tail(private,lab,xbe):
    table={r['trial']:r for r in read(lab/'pacing/pacing.csv')}
    rows=[]
    for trial in ('gateB3peak','gateNB3peak'):
        trace=(private/(trial+'.bin')).read_bytes()
        assert hashlib.sha256(trace).hexdigest()==table[trial]['trace']
        assert table[trial]['xbe']==xbe
        header=struct.unpack_from('<64I',trace)
        assert header[45]==36 and header[25]==577455 and header[22]
        part=[r for r in struct.iter_unpack('<9I',trace[256:]) if r[0]>=578000000]
        assert len(part)==1697 and all(r[5] and r[6] for r in part)
        rows.append(part)
    return rows


def analyze(lab, private, media, out):
    path=lab/'lan/timing.py'
    assert hashlib.sha256(path.read_text().encode()).hexdigest()=='45247e69b084a2e6e03cba5abf45102164d42766fb8fb562423d323320af065d'
    spec=importlib.util.spec_from_file_location('timing',path)
    timing=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(timing)
    movies={r['label']:r for r in read(lab/'movies/movies.csv')}
    previous=read(lab/'lan/timing/seconds.csv')
    specimens=[]
    one=[]
    controls=[]
    resolution=[]
    windows=[]
    for film,filename in NAMES.items():
        mp4=media/filename
        ident=digest(mp4)
        offsets=[x[0] for x in timing.table(mp4)]
        assert offsets==sorted(offsets)
        pairs=[]
        for route in 'LN':
            key='full'+route+film
            record=movies[key]
            meta,h,r=timing.load(private/key,ident)
            assert meta['media']==record['source_sha256']==ident
            assert meta['xbe']==record['xbe'] and record['trace']==meta['trace_sha256']
            assert len(r)==len(offsets) and int(record['expected'])==len(r)
            assert int(record['mix_missed'])==h['MISSING'] and int(record['mix_errors'])==0
            pairs.append((meta,h,r))
            specimens.append(dict(label=key, xbe=meta['xbe'], source=ident, trace=meta['trace_sha256'],
                                  frames=len(r), mixer_missing=h['MISSING'], free_low_KiB=h['KIBMIN'],
                                  limit=h['LIMIT'], pre_ms=h['PRE']/48, high_ms=h['HIGH']/48))
        (ml,hl,a),(mn,hn,b)=pairs
        assert ml['xbe']==mn['xbe'] and hl['FPS1000']==hn['FPS1000']
        fps=hl['FPS1000']//1000
        assert fps in (24,30)
        rows=bins(a,b,offsets,fps,fps,0)
        one.extend(dict(film=film,**r._asdict()) for r in rows)
        if film in ('B3','S3'):
            check=[s for s in previous if s['code']==film]
            assert len(check)+1==len(rows)
            for s,q in zip(check,rows):
                assert float(s['start_s'])==q.start and float(s['end_s'])==q.end
                assert abs(float(s['MiB'])-q.mib)<.00000051
                assert round(float(s['disk_busy_s'])*1e3)==q.local
                assert round(float(s['disk_idle_s'])*1e3)==q.target-q.local
                assert round(float(s['lan_busy_s'])*1e3)==q.network
        for factor in (.25,.5,1,2):
            step=round(fps*factor)
            for phase in (0,step//2):
                resolution.append(dict(film=film,frames_per_bin=step,phase_frames=phase,
                                       **bounds(bins(a,b,offsets,fps,step,phase))))
        if film=='B3':
            ca,cb=tail(private,lab,ml['xbe'])
            aa,bb=a[578*fps:],b[578*fps:]
            assert [z[0] for z in ca]==[z[0] for z in cb]==[z[0] for z in aa]==[z[0] for z in bb]
            for route,local,net in [('full',aa,bb),('seek',ca,cb)]:
                lo,hi=8*fps,27*fps
                def busy(r):
                    return r[hi][1]-r[lo][1]-r[hi][2]+r[lo][2]
                def span(r):
                    return r[hi][6]-r[lo][6]
                data=(offsets[605*fps]-offsets[586*fps])/MIB
                controls.append(dict(B3=route,start=586,end=605,MiB=data,local_busy_ms=busy(local),
                    net_busy_ms=busy(net),delta_ms_MiB=(busy(net)-busy(local))/data,
                    extra_vblanks=span(net)-span(local)))
        if film=='T3':
            continue
        for start,end in ([(435,438),(542,566),(566,585),(585,604),(542,604)]
                           if film=='B3' else [(828,871),(838,871)]):
            i,j=start*fps,end*fps
            duration=(a[j][1]-a[i][1])/1e3
            demand=(offsets[j]-offsets[i])/MIB
            net_ms=sum(s.gap for s in rows[start:end])
            for cap in (2,12,20):
                covered=bisect.bisect_right(offsets,offsets[i]+cap*MIB)-1
                free = 0.
                low = None
                for k in range(i+1, len(a)):
                    free = max(0., free+(offsets[k]-offsets[k-1])/MIB-(.0625/.128)/fps)
                    if free >= cap-.25:
                        low = k
                        break
                windows.append(dict(film=film,start=start,end=end,demand_MiB=demand,excess_ms=net_ms,
                    ring_MiB=cap,no_recv_coverage_s=(covered-i)/fps,
                    continuous_pulse_to_urgent_s=(low-i)/fps if low else None,
                    min_average_refill_MiB_s=max(0,demand-(cap-2))/duration,
                    max_average_at_46_MiB_s=(demand-net_ms/46)/duration,
                    range_below_64_at_s=bisect.bisect_left(offsets,mp4.stat().st_size-64*MIB)/fps))
    out.mkdir(parents=True,exist_ok=False)
    for name,group in [('slots',one),('inputs',specimens),('resolution',resolution),
                       ('repeat',controls),('windows',windows)]:
        write(out/(name+'.csv'),group)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('lab',type=Path)
    parser.add_argument('private',type=Path)
    parser.add_argument('media',type=Path)
    parser.add_argument('out',type=Path)
    args=parser.parse_args()
    if not __debug__:
        raise RuntimeError('Keep validation assertions enabled')
    analyze(args.lab,args.private,args.media,args.out)
