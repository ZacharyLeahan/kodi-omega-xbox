#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Quantized 60 Hz trace replay, with explicit wake and GPU service assumptions."""
from collections import Counter
from pathlib import Path
from statistics import median
import math, struct, sys


def report(slots, targets, fps):
    gaps = [b-a for a,b in zip(slots,slots[1:])]
    expected = [b-a for a,b in zip(targets,targets[1:])]
    off = sum(a != b for a,b in zip(expected,gaps))
    return dict(holds=dict(sorted(Counter(gaps).items())), off=off,
                outside=sum(g not in (math.floor(60/fps),math.ceil(60/fps)) for g in gaps),
                max_hold=max(gaps), drift=slots[-1]-targets[-1])


def simulate(path):
    data=Path(path).read_bytes()
    h=struct.unpack_from('<64I',data)
    assert h[0]==0x464d4f31 and h[45] in [32,36]
    rows=list(struct.iter_unpack('<8I' if h[45]==32 else '<9I',data[256:]))
    assert len(rows)==h[23] and all(x[5] and x[6] for x in rows)
    fps=h[4]/1000
    period=1000/60
    slots=[r[6]-h[51] for r in rows]
    pts=[r[0]/1000 for r in rows]
    target=[3+math.floor(ms/period+0.5001) for ms in pts]
    draws=[r[7]/1000 for r in rows]
    extras=sum(b[5]-a[5]-1 for a,b in zip(rows,rows[1:]))
    print(Path(path).name,'draws',len(draws),'median ms',round(median(draws),3),
          'extra swap serials',extras,'display Hz',round((h[52]-h[51])*1000/(h[9]-h[8]),3))
    print('observed      ',report(slots,target,fps))
    # Input order, actual per-frame render costs, measured PTS. The trace does
    # not contain picture availability, submission time or GPU service time.
    # These three scenarios are conditional bounds, not performance predictions.
    for label,wake,gpu,stall in [('short',1,2,0),('moderate',4,5,0),('long',7,8,0),('75ms delay',4,5,75)]:
        submitted=-1e6
        shown=[]
        for i,(due,cost) in enumerate(zip(target,draws)):
            start=max((due-2)*period,submitted)+wake
            if i==len(draws)//2:
                start+=stall
            rendered=start+cost
            gate=(due-1)*period
            submitted=rendered if rendered>=gate else gate+wake
            # A queued previous frame releases the next slot at the blank.
            if shown:
                submitted=max(submitted,shown[-1]*period)
            shown.append(math.floor((submitted+gpu)/period)+1)
        assert all(a<b for a,b in zip(shown,shown[1:]))
        print(f'{label:14s}',report(shown,target,fps))


if __name__=='__main__':
    for p in sys.argv[1:]:
        simulate(p)
