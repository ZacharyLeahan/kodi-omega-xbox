# SPDX-License-Identifier: GPL-2.0-or-later
"""Normalize each physical replay, including per-packet durations, without exporting input bytes."""
import argparse,importlib.util,hashlib,csv,json,struct
from pathlib import Path
from statistics import mean
from headroom import describe

def module(name,p):
    spec=importlib.util.spec_from_file_location(name,p)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def emit(p,rows):
    with p.open('x',newline='') as f:
        w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def export(args):
    folder=args.out
    folder.mkdir(exist_ok=False)
    root=args.tests
    audit=module('score',root/('spatial' if args.study=='uv' else args.study)/'score.py')
    if args.study=='uv':
        audit.LABELS=module('uv_score',root/'uv/uv_score.py').LABELS
    xbe,exe=sha(args.xbe),sha(args.xbe.with_suffix('.exe'))
    passes,limits,windows=[],[],[]
    for path in args.receipts:
        identity=json.loads(path.with_suffix('.identity').read_text())
        trace=path.with_suffix('.bin')
        if not (identity['regular'] and identity['xbe']==xbe and identity['pe']==exe and
                identity['run']==sha(path) and identity['trace']==sha(trace)):
            raise ValueError('receipt mismatch')
        data=audit.read(path,False)
        meta=data[0][0]
        if set(m['variant'] for m,_,_ in data)!=set(audit.LABELS):
            raise ValueError('incomplete cohort')
        raw_rows=json.loads(path.read_text(encoding='utf-8-sig'))['rows']
        for row,(m,_,_) in zip(raw_rows,data,strict=True):
            # The spatial scorer checks the loop-filter flag but omits it in
            # its summary. Preserve the raw mode for cross-study comparisons.
            if 'loop_filter' not in m:
                m=dict(m,loop_filter=row['mode'])
            passes.append(dict(receipt=path.stem,xbe=xbe,exe=exe,trace=sha(trace),**m))
        if meta['checked']:continue
        if len(data)!=2*len(audit.LABELS):raise ValueError('expect two orders')
        index=[m['variant'] for m,_,_ in data]
        n=len(audit.LABELS)
        if index[:n]!=index[:n-1:-1]:raise ValueError('missing reverse order')
        windows.extend(audit.compare(data))
        fps=audit.SOURCES[meta['source']]
        packets=meta['packets']
        raw=trace.read_bytes()
        fields=[]
        for j in range(packets):
            pts,size=struct.unpack_from('<ii',raw,16+32*j)
            fields.append(dict(index=j,pts=pts,size=size,**{'m'+str(i):round(ms[j],5) for i,(_,_,ms) in enumerate(data)}))
        emit(folder/(path.stem+'-packets.csv'),fields)
        for i,label in enumerate(audit.LABELS):
            trials=[ms for m,_,ms in data if m['variant']==label]
            if len(trials)!=2:raise ValueError('unbalanced replay')
            avg=[mean(pair) for pair in zip(*trials)]
            for seq,ms in [('first',trials[0]),('second',trials[1]),('mean',avg)]:
                for other in (0,2,4):
                    limits.append(dict(receipt=path.stem,source=meta['source'],variant=label,order=seq,
                                       **describe(ms,fps,other)))
            r=limits[-3]
            print(path.stem,label,r['avg_decoder_fps'],r['peak_ms'],r['gain_pct_q10'])
    emit(folder/'passes.csv',passes)
    if windows:
        emit(folder/'windows.csv',windows)
        emit(folder/'limits.csv',limits)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--study',required=True,choices=('early','spatial','uv'))
    p.add_argument('--tests',type=Path,default=Path(__file__).resolve().parent.parent)
    p.add_argument('--out',required=True,type=Path)
    p.add_argument('--xbe',required=True,type=Path)
    p.add_argument('receipts',nargs='+',type=Path)
    export(p.parse_args())
