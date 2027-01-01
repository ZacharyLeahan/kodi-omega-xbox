# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare donor-label observations with the original picture receipts, without assuming 2:2."""
import argparse, csv, hashlib, json, statistics, sys
from collections import Counter
from pathlib import Path
import av
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'meter'))
from summarize import parse

def require(expr,msg):
    if not expr:
        raise ValueError(msg)

def packet_times(path):
    with av.open(path) as f:
        v,a=f.streams.video[0],f.streams.audio[0]
        require((v.codec_context.width,v.codec_context.height)==(1280,720),'unexpected display size')
        vi,ai=v.index,a.index
        times={vi:[],ai:[]}
        for pkt in f.demux(v,a):
            if pkt.size:
                require(pkt.pts is not None and pkt.duration is not None,'missing packet timestamp')
                times[pkt.stream.index].append((float(pkt.pts*pkt.time_base),float(pkt.duration*pkt.time_base)))
    # MP4 stretches a packet duration to the next PTS even across a gap.
    # Compare with actual decoded sample counts, not the container duration.
    with av.open(path) as source:
        blocks=[(float(r.pts*r.time_base),r.samples/r.sample_rate) for r in source.decode(audio=0)]
    require(len(blocks)>1,'no sound packets')
    audio_gaps=[round(1000*(nxt-t-d),3) for (t,d),(nxt,_) in zip(blocks,blocks[1:]) if abs(nxt-t-d)>.015]
    vs=[t for t,d in sorted(times[vi])]
    dt=[n-t for t,n in zip(vs,vs[1:])]
    require(dt and min(dt)>0,'ambiguous camera samples')
    return vs,min(dt),max(dt),audio_gaps

def compare(root,path,trace):
    with path.open('rb') as f:
        fingerprint=hashlib.file_digest(f,'sha256').hexdigest()
    summary=json.loads((root/(path.stem+'.json')).read_text())
    require(summary['digest']==fingerprint,'stale observations')
    times,lo,hi,audio_gaps=packet_times(path)
    with (root/(path.stem+'.csv')).open(newline='') as f:
        rows=list(csv.DictReader(f))
    require(len(rows)==len(times)==summary['saved_samples'],'camera timestamp count')
    require(all(int(r['sample'])==i for i,r in enumerate(rows)),'indices')
    kept=[(i,int(r['read'])) for i,r in enumerate(rows) if int(r['accepted'])]
    require(len(kept)>=2,'no labels')
    starts=[kept[0]]+[b for a,b in zip(kept,kept[1:]) if a[1]!=b[1]]
    unique=len(set(i for s,i in starts))
    interior=kept[-1][0]-kept[0][0]+1-len(kept)
    require(unique==summary['unique'] and interior==summary['rejected_inside'],'digit counts')
    bad=sum(b!=a+1 for (_,a),(_,b) in zip(starts,starts[1:]))
    comparisons=starts[1:] # first onset may predate the recording
    pairs=list(zip(comparisons,comparisons[1:]))
    require(len(pairs)>1,'need complete intervals')
    delta=[b-a for (a,i),(b,j) in pairs]
    elapsed=[1000*(times[b]-times[a]) for (a,i),(b,j) in pairs]
    intervals=len(pairs)
    same=''
    raw=''
    if trace:
        raw=hashlib.sha256(trace.read_bytes()).hexdigest()
        _,r=parse(trace)
        require(len(r)==19037 and all(row[5] and row[6] and abs(row[0]-i*1e6/30)<=2 for i,row in enumerate(r)),'invalid physical trace')
        same=sum(((r[j][6]-r[i][6])&0xffffffff)==b-a for (a,i),(b,j) in pairs)
    def pct(p):
        return round(sorted(elapsed)[(len(elapsed)*p-1)//100],3)
    valid=lo>.015 and hi<.018 and not interior and not bad
    return dict(capture=path.stem,sha256=fingerprint,trace=raw,samples=len(times),accepted=len(kept),
                first=kept[0][1],last=kept[-1][1],unique=unique,unreadable_inside=interior,
                unexpected_ids=bad,complete_intervals=intervals,receipt_agreement=same,video_timing_valid=int(valid),
                median_ms=round(statistics.median(elapsed),3),p95_ms=pct(95),p99_ms=pct(99),max_ms=pct(100),
                capture_min_ms=round(1000*lo,3),capture_max_ms=round(1000*hi,3),
                audio_gaps_ms=' '.join(map(str,audio_gaps)) or 'none',
                rate=round(1000*intervals/sum(elapsed),4),
                holds=' '.join(f'{s}x{n}' for s,n in sorted(Counter(delta).items())))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('observations',type=Path)
    p.add_argument('recordings',nargs='+',help='CAPTURE.mp4 or CAPTURE.mp4=RECEIPT.bin')
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    items=[]
    for record in args.recordings:
        raw,sep,trace=record.partition('=')
        item=compare(args.observations,Path(raw),Path(trace) if sep else None)
        items.append(item)
        print(item['capture'],item['complete_intervals'],item['receipt_agreement'],item['rate'],item['video_timing_valid'])
    with args.out.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(items[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(items)

if __name__=='__main__':
    main()
