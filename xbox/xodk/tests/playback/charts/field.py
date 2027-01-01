# SPDX-License-Identifier: GPL-2.0-or-later
"""Inspect exact contiguous spans in complete 24 and 30 fps receiver traces.

Use only constant-rate files with a zero video start and no seek. Times use
observed vertical blank counts at nominal 60 Hz. No console access.
"""
from pathlib import Path
import argparse,csv,hashlib,sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'meter'))
from summarize import parse,summary

def measure(path,count):
    h,events=parse(path)
    s=summary(path)
    fps=int(s['fps'])
    if (fps not in (24,30) or fps!=s['fps'] or not 59.5<=s['measured_hz']<=60.5 or
            h['SEEK'] or not h['FINISHED'] or h['ABI']!=36 or not h['WATCH'] or
            h['MIXRATE']!=48000 or count<=fps*5 or h['READERR']):
        raise ValueError('Need complete regular 24/30 fps capture with sound')
    shown=[r for r in events if r[5] and r[6]]
    perfect=(s['decoded']==s['submitted']==s['unique']==len(shown)==count and
             not any(s[k] for k in ('delivery_errors','overflow','late')) and
             all(abs(r[0]*fps-i*1000000)<=fps for i,r in enumerate(shown)))
    out=dict(arm=path.stem,trace=hashlib.sha256(path.read_bytes()).hexdigest(),
             expected=count,shown=len(shown),late=h['LATE'],overflow=h['OVERRUN'],
             ordered=int(perfect),apu=s['apu'],apu_drop=s['apu_drop'],
             missed_ms=round(1000*h['MISSING']/h['MIXRATE'],3),first_scan=s['first_scan_est'])
    # Timing one delivery per source picture assumes an unbroken sequence.
    if not perfect:
        return out
    holds=[(y[6]-x[6])&0xffffffff for x,y in zip(shown,shown[1:])]
    if min(holds)<1 or max(holds)>=3600:
        raise ValueError('bad scanout edge')
    edges=[(i*120+fps)//(2*fps) for i in range(count)]
    wrong=sum(h!=b-a for h,a,b in zip(holds,edges,edges[1:]))
    extra=sum(holds)-edges[-1]
    # Time in draw may include preemption. This is an intentionally optimistic
    # subtraction with a fixed schedule, not a claim about a different scheduler.
    elapsed_us=sum(holds)*1e6/60
    drawn_us=sum(x[7] for x in shown)
    repayment=round((elapsed_us-drawn_us-(count-1)*1e6/fps)/1000,2)
    n=5*fps
    a=max(range(count-n),key=lambda i: (shown[i+n][6]-shown[i][6])&0xffffffff)
    blanks=(shown[a+n][6]-shown[a][6])&0xffffffff
    out.update(wrong_phase=wrong,extra_blanks=extra,draw_ms=round(drawn_us/1000,2),
               after_draw_debit_ms=repayment,worst5_start_s=round(a/fps,4),
               worst5_rate=round(n*60/blanks,4),worst5_blanks=blanks)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('items',nargs='+',help='EXPECTED,PATH.bin')
    args=p.parse_args()
    rows=[measure(Path(q),int(n)) for n,q in (x.split(',',1) for x in args.items)]
    with args.out.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
