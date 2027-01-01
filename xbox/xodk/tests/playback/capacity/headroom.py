# SPDX-License-Identifier: GPL-2.0-or-later
"""What uniform service rate would keep this exact decoder trace on schedule?"""
import argparse, csv, math, statistics
from pathlib import Path

def debt(work, period):
    """Peak cumulative time over budget, with no credit for earlier idle."""
    total, start = 0., 0
    peak = 0., 0, 0
    for i,ms in enumerate(work):
        total += ms - period
        if total <= 0:
            total, start = 0., i+1
        elif total > peak[0]:
            peak = total, start, i+1
    return peak

def multiplier(work, period, lead, extra=0.):
    """Smallest multiplier >= 1 that leaves at most lead periods of debt."""
    low, high = 1., max(1., max(work)/(period-extra))
    if debt(work, period-extra)[0] <= period*lead:
        return low
    for _ in range(44):
        mid = (low+high)*.5
        if debt(work, (period-extra)*mid)[0] > period*lead*mid:
            low = mid
        else:
            high = mid
    return high

def describe(work, fps, extra):
    if not work or not all(math.isfinite(x) and x>0 for x in work):
        raise ValueError('Expected positive decode times')
    if extra<0 or extra>=1000/fps:
        raise ValueError('Invalid per-frame overhead')
    period=1000/fps
    peak,i,j = debt([x+extra for x in work],period)
    lead=peak/period
    targets={}
    for q in (6,10,12,24,48):
        # Extra represents a fixed workload for each source slot. No credit
        # beyond q full frame intervals even with an arbitrarily easy opening.
        hi=multiplier(work,period,q,extra)
        targets['gain_pct_q'+str(q)]=round(100*(hi-1),3)
    _,lo,hi=debt(work,(period-extra)*multiplier(work,period,10,extra))
    return dict(q10_start=lo,q10_end_exclusive=hi,packets=len(work),fps=fps,assumed_extra_ms=extra,
                avg_decoder_fps=round(1000/statistics.mean(work),4),
                peak_ms=round(peak,3),start=i,end_exclusive=j,
                lead_slots=round(lead,3),
                equivalent_active_MiB=round(lead*1280*720*1.5/2**20,3),
                span_gain_pct=round(100*peak/((j-i)*period),3) if j>i else 0,
                **targets)

def read(file):
    with file.open(newline='') as f:
        records=list(csv.DictReader(f))
    if not records or any(int(r['index'])!=i for i,r in enumerate(records)):
        raise ValueError('missing packet')
    if int(records[-1]['pts'])==-1:
        if int(records[-1]['size'])!=0:raise ValueError('expected drain')
        records.pop()
    if (not records or any(int(r['pts'])<0 or int(r['size'])<1 for r in records)
            or len({r['pts'] for r in records})!=len(records)):
        raise ValueError('invalid packet sequence')
    return {k:[float(r[k]) for r in records] for k in records[0] if k.startswith('m') and k[1:].isdigit()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('traces',nargs='+',help='FPS=path to the packet CSV, with m0, m1 etc in ms')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--extra',type=float,nargs='+',default=[0.,2.,4.])
    a=p.parse_args()
    rows=[]
    for arg in a.traces:
        fps,raw=arg.split('=',1)
        path=Path(raw)
        if int(fps) not in (24,25):raise ValueError('expected 720p24 or 25')
        inputs=read(path)
        if not inputs:raise ValueError('no work columns')
        for key,work in inputs.items():
            for extra in a.extra:
                row=describe(work,int(fps),extra)
                rows.append(dict(trace=path.name,column=key,**row))
                if extra==0:
                    print(path.name,key,row['avg_decoder_fps'],row['peak_ms'],
                          row['lead_slots'],row['gain_pct_q12'])
    with a.out.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

if __name__=='__main__':main()
