# SPDX-License-Identifier: GPL-2.0-or-later
"""Export numeric measurements only, keyed to exact traces and binaries.

Each case is ARM,CODE,IMAGE.xbe,SCREEN.bin. No retrieval or console access.
A seek invalidates playback-wide picture pacing. Use named interior intervals.
"""
from pathlib import Path
import argparse,csv,hashlib,statistics
from summarize import summary,parse,pct

def require(flag,note):
    if not flag:
        raise ValueError(note)

def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def spans(code):
    if code in ('LB3','NB3','NB4','NB5','NBzones'):
        return [(542,566),(586,605),(578,635)]
    if code=='NS3':
        return [(838,871)]
    if code.startswith('Y'):
        return [(2,20),(23,39),(1,40)]
    return []

def section(shown,fps):
    a,b=shown[0],shown[-1]
    gaps=[(y[6]-x[6])&0xffffffff for x,y in zip(shown,shown[1:])]
    expected=[(y[0]-x[0])*fps/1e6 for x,y in zip(shown,shown[1:])]
    require(min(gaps)>0 and max(gaps)<3600,'invalid scanout sequence')
    require(min(expected)>0,'reordered or duplicate PTS')
    elapsed=(b[1]-a[1])&0xffffffff
    idle=(b[2]-a[2])&0xffffffff
    holds=[g*1000/60 for g in gaps]
    target=(2,) if fps>=29.99 else (2,3)
    return dict(first_s=round(a[0]/1e6,6),last_s=round(b[0]/1e6,6),
                pictures=len(shown),missing=sum(max(0,round(d)-1) for d in expected),
                pts_anomalies=sum(abs(x-1)>.04 for x in expected),
                presented_fps=round(60*len(gaps)/sum(gaps),4),
                speed=round((b[0]-a[0])*60/1e6/sum(gaps),6),
                busy_pct=round(100*(1-idle/elapsed),2) if elapsed else '',
                normal_hold_pct=round(100*sum(g in target for g in gaps)/len(gaps),3),
                median_ms=round(statistics.median(holds),2),
                p95_ms=round(pct(holds,95),2),p99_ms=round(pct(holds,99),2),
                worst_ms=round(max(holds),2),holds_ge100=sum(h>=100 for h in holds))

def row(key,code,image,trace):
    h,r=parse(trace)
    s=summary(trace)
    fps=s['fps']
    require(h['MIXRATE'] and h['WATCH'] and h['ABI']==36,'instrumentation')
    require(23.9<=fps<=30.1 and 59.5<=s['measured_hz']<=60.5,'unknown cadence')
    require(image.read_bytes()[:4]==b'XBEH','wrong image type')
    info=dict(arm=key,source=code,image=digest(image),trace=digest(trace),
              mixer_ms=round(h['MISSING']*1000/h['MIXRATE'],3),limit=h['LIMIT'],
              pre=h['PRE'],high=h['HIGH'],max_queued=h['MAXQUEUED'])
    for f in ('fps','measured_hz','width','height','decoded','submitted','unique','delivery_errors',
              'first_scan_est','wall','cpu','min_mib','free_close','mix_checked',
              'mix_short','mix_missed','mix_errors','queue_empty','apu','apu_drop',
              'av_est','av_est_p95','max_read_ms','max_decode','mean_draw','direct',
              'stop','eof','seek','seek_delay'):
        info[f]=s.get(f,'')
    shown=[x for x in r if x[5] and x[6]]
    require(len(shown)>1,'no scanout')
    windows=[]
    if not h['SEEK']:
        windows.append(('shown',shown))
    for start,end in spans(code):
        part=[x for x in shown if start*1e6<=x[0]<end*1e6]
        if len(part)>1 and part[0][0]/1e6<=start+1/fps and part[-1][0]/1e6>=end-1.1/fps:
            windows.append((str(start)+'-'+str(end),part))
    require(windows,'no complete intervals')
    return info, [dict(arm=key,source=code,span=label,**section(part,fps)) for label,part in windows]

def export(out,entries):
    runs,segments=[],[]
    for arm,code,image,trace in entries:
        require(arm.isalnum() and code.isalnum() and arm not in {r['arm'] for r in runs},'arm')
        s,windows=row(arm,code,Path(image),Path(trace))
        runs.append(s)
        segments.extend(windows)
        print(arm,code,s['unique'],s['cpu'],s['mixer_ms'],s['apu'],s['delivery_errors'],
              [(w['span'],w['presented_fps']) for w in windows])
    out.mkdir(exist_ok=False)
    for name,rows in (('runs',runs),('windows',segments)):
        with (out/(name+'.csv')).open('x',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(rows)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('cases',nargs='+')
    a=p.parse_args()
    export(a.out,[entry.split(',') for entry in a.cases])
