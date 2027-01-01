# SPDX-License-Identifier: GPL-2.0-or-later
"""Match externally saved Xbox scanout gaps to host-demux AVIO requests."""
from pathlib import Path
import argparse,csv,struct,sys
from collections import Counter

def match(data,reads):
    h=struct.unpack_from('<64I',data)
    if h[0]!=0x464d4f31 or h[45] not in (32,36) or not h[4] or len(data)!=256+h[45]*h[23]:
        raise ValueError('Invalid FMO1 screen log')
    rows=list(struct.iter_unpack('<%dI'%(h[45]//4),data[256:]))
    large=[(int(r['last_video_us']),int(r['offset'])) for r in reads if int(r['requested'])>=1048576 and int(r['packets'])]
    for i,(a,b) in enumerate(zip(rows,rows[1:])):
        delta=(b[6]-a[6])&0xffffffff
        if delta<6 or not a[6] or not b[6] or b[0]<=a[0] or (b[0]-a[0])*h[4]>1.1e9:continue
        (pts,offset)=min(large,key=lambda r:abs(r[0]-a[0]))
        yield dict(draw=i,display_us=a[0],ticks=delta,idle_ms=(b[2]-a[2])&0xffffffff,
                   nearest_refill_us=pts,request_start=offset,lag_frames=round((pts-a[0])*h[4]/1e9,4))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trace',type=Path)
    p.add_argument('requests',type=Path)
    args=p.parse_args()
    with args.requests.open(newline='') as f:
        rows=list(match(args.trace.read_bytes(),csv.DictReader(f)))
    if not rows:sys.exit('No ≥6-tick continuous gaps')
    w=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    print('%d gaps matched to %d callbacks'%(len(rows),len(set(r['request_start'] for r in rows))),Counter(r['lag_frames'] for r in rows),file=sys.stderr)
