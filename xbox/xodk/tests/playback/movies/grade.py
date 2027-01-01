# SPDX-License-Identifier: GPL-2.0-or-later
"""Verify identity and score full movie traces. See criteria.md for release gates."""
from pathlib import Path
from collections import Counter
from statistics import mean, median
from hashlib import sha256
import csv, json, sys, argparse, math
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'meter'))
from summarize import summary, parse, pct

def require(ok,reason):
    if not ok: raise ValueError(reason)
def cpu(a,b):
    times=(b[1]-a[1])&0xffffffff
    return round(100*(1-((b[2]-a[2])&0xffffffff)/times),2) if times else None
def window(rows,lo,hi,nominal,hz):
    span=rows[lo:hi]
    elapsed=((span[-1][6]-span[0][6])&0xffffffff)/hz
    gaps=[(b[6]-a[6])&0xffffffff for a,b in zip(span,span[1:])]
    return dict(start_s=round(span[0][0]/1e6,3),n=len(span),seconds=round(elapsed,4),
                fps=round((len(span)-1)/elapsed,3),busy=cpu(span[0],span[-1]),
                worst_ms=round(1000*max(gaps)/hz,2),paced_pct=round(100*sum(g in nominal for g in gaps)/len(gaps),3))
def grade(info,film,p,changes=None):
    m=info
    require(m['media']==film['sha256'] and int(film['frames'])==int(m['expected']),'movie mismatch')
    require(m['trace_sha256']==sha256(p.read_bytes()).hexdigest(),'stale trace')
    require(m['completion'][-1][1]['state']=='idle','incomplete return')
    a,rows=parse(p)
    s=summary(p)
    count=int(film['frames'])
    fps=int(film['fps'])
    title=film['filename'][0]
    dims=(1280,dict(B=720,S=546,T=572)[title])
    code=m['code']
    require(code[1:]==title+film['filename'][-5] and code[0] in 'LN','label mismatch')
    require(s['eof'] and not s['seek'] and s['first']==0 and s['fps']==fps,'partial movie')
    require((s['width'],s['height'])==dims and s['hz']==48000,'unexpected format')
    require(s['measured_hz'] and abs(s['measured_hz']-60)<.2,'unexpected refresh')
    require(s['mix_checked'] and s['apu_rate']==48000,'missing audio evidence')
    hz=s['measured_hz']
    valid=[x for x in rows if x[5] and x[6]]
    gaps=[(y[6]-x[6])&0xffffffff for x,y in zip(valid,valid[1:])]
    require(min(gaps)>0 and max(gaps)<3600,'implausible scanout gap')
    grid=all(abs(row[0]-i*1e6/fps)<=2 for i,row in enumerate(valid))
    slots=(2,3) if fps==24 else (2,)
    ideal=[round(i*60/fps+.0001) for i in range(len(valid))]
    paced=sum(g in slots for g in gaps)
    phase=sum(g==e-d for g,d,e in zip(gaps,ideal,ideal[1:]))
    if changes is not None:
        for i,g in enumerate(gaps):
            if g!=ideal[i+1]-ideal[i]:
                changes.append(dict(label=m['label'],gap_index=i,refreshes=g))
    per=100*paced/len(gaps)
    speed=(valid[-1][0]-valid[0][0])/1e6*hz/sum(gaps)
    checks={
        'pictures':(grid and s['decoded']==s['submitted']==s['shown']==s['unique']==count and
                    not any(s[k] for k in ('delivery_errors','cadence_errors','missing','reverse','overflow'))),
        'speed':.995<=speed<=1.005,
        'holds':max(gaps)<6,
        'mixer':not any(s[k] for k in ('mix_missed','mix_errors','mix_short')),
        'device':s['apu']==s['apu_drop']==0,
        'av_estimate':s['av_est_p95']<=60,
        'cadence':per>=95
    }
    shortest=int(float(film['peak_start_seconds'])*fps+.5)
    windows=[]
    def add(kind,lo,hi):
        if 0<=lo<hi-1<=len(valid)-1:
            windows.append(dict(run=m['label'],kind=kind,**window(valid,lo,hi,slots,hz)))
    if grid and len(valid)==count:
        # Include the boundary picture for a full N source intervals.
        add('peak_1s',shortest,shortest+fps+1)
        add('around_peak',shortest-5*fps,shortest+5*fps+1)
        if title=='B':
            for name,lo,n in [('credit_1',543*fps+1,570),('credit_2',586*fps,570),('residual',466*fps+2,30),('action',424*fps,420)]:
                add(name,lo,lo+n+1)
        if title=='S':
            add('dragon',198*fps,203*fps+1)
            add('residual',384*fps,389*fps+1)
            add('credit_1',828*fps+16,847*fps+17)
        if title=='T':
            add('action',461*fps+19,480*fps+20)
            add('robot',468*fps+7,473*fps+8)
            add('credit_1',592*fps+12,611*fps+13)
        for seconds in (1,5,20):
            n=seconds*fps
            if n>=len(valid):continue
            i=max(range(len(valid)-n),key=lambda i: (valid[i+n][6]-valid[i][6])&0xffffffff)
            add('slowest_'+str(seconds)+'s',i,i+n+1)
        n=min(5*fps,len(valid)-1)
        i=min(range(len(valid)-n),key=lambda i: (valid[i+n][2]-valid[i][2])&0xffffffff)
        add('least_idle_5s',i,i+n+1)
    progress={
        'label':m['label'],'input':code,'source_sha256':m['media'],'xbe':m['xbe'],
        'trace':m['trace_sha256'],'width':dims[0],'height':dims[1],'expected':count,
        'measured_rate':round((len(valid)-1)*hz/sum(gaps),4),'speed_x':round(speed,6),
        'nominal_pct':round(per,3),'phase_pct':round(100*phase/len(gaps),3),'intervals':len(gaps),
        'wrong_length':len(gaps)-paced,'missing_ms':round(1000*s['mix_missed']/s['mixer_rate'],3),
        'warn_empty':bool(s['queue_empty']),'rpc_ack_ms':round(1000*m['ack_s'],1),
        'failures':','.join(k for k,v in checks.items() if not v) or 'none'}
    for key in ('fps','measured_hz','first_scan_est','first_draw','decoded','submitted','shown','unique','delivery_errors','missing',
                'wall','cpu','min_mib','free_open','free_close','direct','mean_draw','max_draw','max_read_ms','max_decode',
                'queue_empty','mix_checked','mix_missed','mix_errors','mix_excl','apu','apu_drop','lead_ms','av_est',
                'av_est_p95','p95_hold','p99_hold','max_hold','holds_ge100','audio_seconds','last','stop'):
        progress[key]=s[key]
    progress['median_hold']=round(median(gaps)*1000/60,2)
    for key in ('mix_short','reverse','cadence_errors','overflow'):
        progress[key]=s[key]
    progress['gaps']=' '.join(f'{slots}x{n}' for slots,n in sorted(Counter(gaps).items()))
    return progress,windows

def write(p,rows):
    if not rows:return
    with p.open('w',newline='',encoding='utf-8') as f:
        out=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        out.writeheader()
        out.writerows(rows)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('films',type=Path,help='directory with verified.csv and bitrates.csv')
    ap.add_argument('results',nargs='+',type=Path,help='individual complete lab JSON records with adjacent .bin')
    ap.add_argument('--out',type=Path)
    args=ap.parse_args()
    sources={}
    for name in ['verified','bitrates']:
        with (args.films/(name+'.csv')).open(encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):sources.setdefault(r['filename'],{}).update(r)
    by_hash={a['sha256']:a for a in sources.values()}
    rows,windows,changes=[],[],[]
    for p in args.results:
        data=json.loads(p.read_text())
        row,detail=grade(data,by_hash[data['media']],p.with_suffix('.bin'),changes)
        rows.append(row)
        windows.extend(detail)
        print(row['label'],row['unique'],row['measured_rate'],row['nominal_pct'],row['missing_ms'],
              row['max_hold'],row['av_est_p95'],row['cpu'],row['min_mib'],row['failures'])
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
        write(args.out/'movies.csv',rows)
        write(args.out/'stress.csv',windows)
        with (args.out/'intervals.csv').open('w',newline='',encoding='utf-8') as f:
            table=csv.DictWriter(f,fieldnames=['label','gap_index','refreshes'],lineterminator='\n')
            table.writeheader()
            table.writerows(changes)
