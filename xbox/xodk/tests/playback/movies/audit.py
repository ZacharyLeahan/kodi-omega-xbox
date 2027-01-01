# SPDX-License-Identifier: GPL-2.0-or-later
"""Recalculate movie delivery/rate and holds from compact public observations."""
import argparse, csv, math, statistics
from pathlib import Path
from collections import Counter

def require(condition, label, problem):
    if not condition:
        raise ValueError(f'{label}: {problem}')

def expected(fps,n):
    if fps not in (24,30):
        raise ValueError('only integral 24 and 30 fps on 60 Hz in this batch')
    # Half refreshes round toward the next slot, anchored to picture zero.
    def slot(i):
        return (i*120+fps)//(fps*2)
    return [slot(i+1)-slot(i) for i in range(n)]

def audit(movies,changes):
    """Counter values remain reported observations. Recheck timing separately."""
    variants={}
    for row in changes:
        key=row['label']
        i=int(row['gap_index'])
        value=int(row['refreshes'])
        overrides=variants.setdefault(key,{})
        require(i not in overrides and i>=0 and value>0,key,'bad or duplicated exception')
        overrides[i]=value
    seen=set()
    digest_set=set()
    for m in movies:
        k=m['label']
        require(k not in seen and m['trace'] not in digest_set,k,'repeated trace')
        seen.add(k)
        digest_set.add(m['trace'])
        f=float(m['fps'])
        hz=float(m['measured_hz'])
        count=int(m['expected'])
        require(59.8<hz<60.2 and count>1,k,'refresh or count')
        for field in ('decoded','submitted','shown','unique'):
            require(int(m[field])==count,k,field)
        require(int(m['intervals'])==count-1 and int(m['missing'])==int(m['delivery_errors'])==0,k,'delivery')
        ideal=expected(int(f),count-1)
        data=ideal.copy()
        for i,v in variants.get(k,{}).items():
            require(i<len(data) and v!=data[i],k,'spurious exception')
            data[i]=v
        histogram=' '.join(f'{g}x{n}' for g,n in sorted(Counter(data).items()))
        require(histogram==m['gaps'],k,'histogram')
        def near(name,calc,places=2):
            require(abs(float(m[name])-calc)<.501*10**(-places),k,name)
        seconds=sum(data)/hz
        near('measured_rate',len(data)/seconds,4)
        near('speed_x',int(m['last'])/1e6/seconds,6)
        require(abs(int(m['last'])-len(data)*1e6/f)<=2,k,'end timestamp')
        nonstandard=sum(g not in ({2,3} if f==24 else {2}) for g in data)
        require(nonstandard==int(m['wrong_length']),k,'bad cadence')
        near('nominal_pct',100*(1-nonstandard/len(data)),3)
        near('phase_pct',100*(1-len(variants.get(k,{}))/len(data)),3)
        times=sorted(g*1000/60 for g in data)
        for field,p in (('p95_hold',95),('p99_hold',99),('max_hold',100)):
            near(field,times[math.ceil(len(times)*p/100)-1])
        near('median_hold',statistics.median(times))
        require(int(m['holds_ge100'])==sum(g>=6 for g in data),k,'hitches')
        near('missing_ms',int(m['mix_missed'])*1000/48000,3)
    require(seen and not (variants.keys()-seen),'all','unpaired traces')
    return len(seen)

def rows(path):
    with path.open(encoding='utf8',newline='') as stream:
        return list(csv.DictReader(stream))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('dir',type=Path,nargs='?',default=Path(__file__).resolve().parent)
    a=p.parse_args()
    n=audit(rows(a.dir/'movies.csv'),rows(a.dir/'intervals.csv'))
    print('Checked',n,'complete traces, scanout intervals, holds and mixer totals')
