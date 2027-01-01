# SPDX-License-Identifier: GPL-2.0-or-later
"""Check 24/25 fps packet cohorts against earlier probes and aggregate OXOS samples."""
from pathlib import Path
from statistics import mean
import csv,sys,struct,argparse,hashlib

def read(path):
    data=path.read_bytes()
    n,m,_,_=struct.unpack_from('<4I',data)
    items=list(struct.iter_unpack('<4i4I',data[16:]))
    assert len(items)==n+m
    return items[:n]

def tables(raw,p3,out):
    def csvfile(p):
        with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
    def emit(file,rows):
        with (out/file).open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
            writer.writeheader()
            writer.writerows(rows)
    phases=[]
    keys=[]
    for tag,control,rate,cohorts in (
        ('bankFusion24','long24',24,[(0,553),(553,1017),(600,951),(720,820)]),
        ('bankFusion25','end25',25,[(0,550),(648,1100)])):
        live=read(raw/(tag+'.bin'))
        core=csvfile(p3/'assembly'/(control+'-packets.csv'))
        types={row[2]:row[3] for row in live}
        # Each decoded output can lag an input packet, so key by output PTS.
        for i in range(1100):
            assert int(core[i]['index'])==i and (int(core[i]['pts']),int(core[i]['size']))==live[i][:2]
            assert types[live[i][0]] in (1,2,3)
        for a,b in cohorts:
            for kind in (0,1,2,3):
                group=[i for i in range(a,b) if not kind or types[live[i][0]]==kind]
                if not group:continue
                sig=hashlib.sha256(b''.join(struct.pack('<ii',*live[i][:2]) for i in group)).hexdigest()
                base=[float(core[i]['m0']) for i in group]
                full=[live[i][6]/733333.333 for i in group]
                phases.append(dict(trace=tag,control=control,start=a,end_exclusive=b,
                    input=['all','I','P','B'][kind],count=len(group),mean_bytes=round(mean(live[i][1] for i in group)),
                    core_mean_ms=round(mean(base),3),app_decode_mean_ms=round(mean(full),3),
                    core_total_ms=round(sum(base),2),core_excess_ms=round(sum(base)-1000*len(group)/rate,2),
                    pts_size_sha256=sig))
    for tag in ('bankFusion24','bank24','bankNormal24','deep24','pure24'):
        rows=read(raw/(tag+'.bin'))
        types={r[2]:r[3] for r in rows}
        for i in (285,553,721,862,1006,1145):
            if i>=len(rows):continue
            row=rows[i]
            assert types[row[0]]==1
            keys.append(dict(trace=tag,index=i,bytes=row[1],pre_decode_ms=row[4]-rows[i-1][5],
                             packet_ms=round(row[6]/733333.333,3)))
    ox=csvfile(p3/'packet-comparison.csv')
    profiles=[]
    for t in ('I','P','B'):
        for a,b in ((0,1<<24),(500,1400)):
            group=[r for r in ox if r['input_type']==t and a<=int(r['size'])<b]
            if not group:continue
            count=lambda key:sum(int(r[key] or 0) for r in group)
            samples=count('samples')
            profiles.append(dict(input=t,min_bytes=a,max_exclusive=b,
                captures=len(set(r['capture'] for r in group)),packet_calls=len(group),
                distinct_positions=len(set(r['index'] for r in group)),samples=samples,
                scheduled_mean_ms=round(mean(float(r['cpu_ms']) for r in group),3),
                **{key+'_pct':round(100*count('self_'+key)/samples,2)
                   for key in ('weight','qpel','chroma_mc','cabac','prefetch','other_mc')}))
    out.mkdir(parents=True,exist_ok=True)
    emit('phases.csv',phases)
    emit('gaps.csv',keys)
    emit('oxos.csv',profiles)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('raw','p3','out'):p.add_argument(key,type=Path)
    args=p.parse_args()
    tables(args.raw,args.p3,args.out)
