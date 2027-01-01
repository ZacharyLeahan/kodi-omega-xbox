# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare matched opening intervals without counting the controller Stop."""
import argparse,csv,hashlib,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'meter'))
from report import summarize
from takes import section
from summarize import parse

def opening(path):
    h,r=parse(path)
    s=summarize(path.read_bytes())
    if (s['fps']!=30 or s['width']!=1280 or s['height']!=720 or
            s['mode']=='untagged' or h['SEEK'] or h['LATE'] or h['OVERRUN'] or
            s['swap_fail'] or s['waiting'] or h['READERR'] or
            len(r)<601 or not all(x[5] and x[6] for x in r)):
        raise ValueError('Incomplete, discontinuous or unmarked opening')
    if any(abs(row[0]*30-i*1000000)>30 for i,row in enumerate(r[:601])):
        raise ValueError('Expected picture sequence 0 to 600 inclusive')
    result=section(r[:601],30)
    draw=[row[7] for row in r[:600]]
    slow=sum(t>2000 for t in draw) if s['timing_inference_only'] else ''
    return dict(arm=path.stem,trace=s['sha256'],mode=s['mode'],limit=s['lead_limit'],
                slots=s['slots'],draw_ms=round(sum(draw)/1000,3),
                slow_inferred=slow,**result)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('traces',type=Path,nargs='+')
    args=p.parse_args()
    rows=[opening(t) for t in args.traces]
    with args.out.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
