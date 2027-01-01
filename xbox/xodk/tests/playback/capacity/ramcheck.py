# SPDX-License-Identifier: GPL-2.0-or-later
"""Cross-check the saved timing summaries with only measurements. No media or SDK."""
from pathlib import Path
from collections import defaultdict
from statistics import mean
import argparse,csv,hashlib,re,struct
from headroom import describe, read

def require(value, message):
    if not value:raise ValueError(message)

def lines(file):
    with file.open(newline='') as f:
        return list(csv.DictReader(f))

def check(root):
    allruns=lines(root/'passes.csv')
    require(len({r['xbe'] for r in allruns})==1,'mixed image')
    require(len({r['exe'] for r in allruns})==1,'mixed PE')
    windows=lines(root/'windows.csv')
    limits=lines(root/'limits.csv')
    receipts=defaultdict(list)
    for r in allruns:
        for key in ('exe','xbe','trace','pts_size_sha256','stream_sha256'):
            require(re.fullmatch('[0-9a-f]{64}',r[key]),key)
        require(r['loop_filter']=='48' and int(r['packets'])>0,'mode')
        receipts[r['receipt']].append(r)
    groups={}
    count=0
    for name,runs in receipts.items():
        src=runs[0]['source']
        checked=runs[0]['checked']
        require(src in ('Y72024fast','Y72025fast'),'source')
        fps=int(src[4:6])
        keys=['pts_size_sha256','stream_sha256','source','packets','trace','checked','pixel_signature']
        require(all(len({r[k] for r in runs})==1 for k in keys),'pass identity')
        require([int(r['run']) for r in runs]==list(range(len(runs))),'pass numbers')
        order=[r['variant'] for r in runs]
        if checked=='1':
            require(runs[0]['pixel_signature'] and len(order)==len(set(order)),'missing check')
            require((src,checked) not in groups,'duplicate group')
            groups[src,checked]=order
            continue
        require(checked=='0' and all(not r['pixel_signature'] for r in runs),'timed with signature')
        n=len(order)//2
        require(order==order[:n]+order[:n][::-1] and n==len(set(order)),'pass order')
        require((src,checked) not in groups,'duplicate group')
        groups[src,checked]=order[:n]
        path=root/(name+'-packets.csv')
        times=read(path)
        records=lines(path)
        require(len(records)==1100 and len(times)==len(order),'coverage')
        pts=hashlib.sha256(b''.join(struct.pack('<ii',int(r['pts']),int(r['size'])) for r in records)).hexdigest()
        require(pts==runs[0]['pts_size_sha256'],'timed metadata')
        for i,r in enumerate(runs):
            require(abs(sum(times['m'+str(i)])+float(r['drain_ms'])-float(r['tsc_ms']))<.01,'elapsed mismatch')
        baseline=None
        for i,label in enumerate(order[:n]):
            a,b=times['m'+str(i)],times['m'+str(len(order)-1-i)]
            average=list(map(mean,zip(a,b)))
            if baseline is None:baseline=average
            for w in windows:
                if w['source']!=src or w['picture']!='all' or w['variant']!=label:continue
                lo,hi=int(w['start']),int(w['end_exclusive'])
                require(abs(sum(average[lo:hi])-float(w['avg_ms']))<.01,'window total')
                require(abs(100*(sum(baseline[lo:hi])/sum(average[lo:hi])-1)-float(w['throughput_gain_pct']))<.001,'speed')
            for seq,values in [('first',a),('second',b),('mean',average)]:
                subset=[r for r in limits if (r['receipt'],r['variant'],r['order'])==(name,label,seq)]
                require(sorted(float(r['assumed_extra_ms']) for r in subset)==[0,2,4],'overhead cases')
                for row in subset:
                    summary=describe(values,fps,float(row['assumed_extra_ms']))
                    for k,v in summary.items():
                        require(abs(float(row[k])-v)<=.010001,'limit '+k)
                    count+=1
    for rate in (24,25):
        src='Y720'+str(rate)+'fast'
        require(groups[src,'1']==groups[src,'0'],'signature order')
    require(len(groups)==4 and count==len(limits),'incomplete study')
    print('PASS',root.name,len(allruns),'decoder passes,',count,'budget rows,',len(windows),'phase rows available')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('study',type=Path,nargs='+')
    for folder in p.parse_args().study:
        check(folder)
