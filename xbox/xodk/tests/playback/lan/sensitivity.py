# SPDX-License-Identifier: GPL-2.0-or-later
"""Scenario bounds on an immediately usable prefetch. No claims about actual occupancy."""
from pathlib import Path
import csv
import math

import argparse
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("directory",type=Path)
here=p.parse_args().directory.resolve(strict=True)
summary={r["code"]:r for r in csv.DictReader((here/"full.csv").open())}
windows=[r for r in csv.DictReader((here/"windows.csv").open()) if r["label"]=="hot" and int(r["end_s"].split(".")[0])-int(r["start_s"].split(".")[0])==19]
result=[]
for win in windows:
    src=win["code"]
    info=summary["N"+src]
    width,height,fps=(1280,720,30) if src=="B3" else (1280,546,24)
    frame_bytes=((width+127)&~63)*((height+63)&~31)*3//2
    base_time=float(info["high_ms"])/1000
    base_frames=int(info["frame_limit"])
    base_cpu=float(win["delta_cpu_s"])
    local_idle=float(win["disk_idle_s"])
    mib=float(win["MiB"])
    for cap in (2,12,20):
        more=cap-2
        # Given the measured baseline limit = floor(free/(2*frame_bytes)),
        # the same available memory minus the extra prefetch has two
        # possible floor outcomes. The default minimum is 12 pictures.
        lo=base_frames-math.ceil(more*2**20/(2*frame_bytes))
        hi=base_frames-math.floor(more*2**20/(2*frame_bytes))
        def high(x):return max(.25,(x-4)/fps) if x>12 else .25
        shifted=more*base_cpu/mib
        # Approximation only. Assumes linear added CPU cost and perfect
        # transfer of the extra ring contents to previously idle time.
        residual=base_cpu*(1-more/mib)-local_idle
        result.append(dict(code=src,start=win["start_s"],end=win["end_s"],target_mib=cap,
                       ideal_extra_cpu_shift_s=shifted,remaining_busy_excess_s=max(0.,residual),
                       min_limit=max(lo,12),max_limit=max(hi,12),
                       min_high_ms=high(lo)*1000,max_high_ms=high(hi)*1000,
                       min_high_loss_ms=1000*(base_time-high(hi)),max_high_loss_ms=1000*(base_time-high(lo))))
with (here/"sensitivity.csv").open("x",newline="") as f:
    writer=csv.DictWriter(f,list(result[0]))
    writer.writeheader()
    for row in result:
        writer.writerow({k:round(v,4) if isinstance(v,float) else v for k,v in row.items()})
print((here/"sensitivity.csv").read_text())
