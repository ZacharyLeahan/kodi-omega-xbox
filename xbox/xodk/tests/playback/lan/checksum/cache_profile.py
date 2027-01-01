# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare physical XODK cache captures. Export groups and counts only.

The counter deltas span successive samples across context switches. Their sums
measure traffic during a sampled run. A sample's leaf is not the owner of the
entire preceding interval. Never attribute the deltas to individual functions.
"""
from collections import Counter
from pathlib import Path
import argparse,csv,json
from profile_rx import analyze

def measure(path):
    raw=path.read_bytes()
    meta=analyze(raw)
    t=json.loads(raw)
    c=t['cpuSamples']
    if t.get('isXemu',True) or c['hz']!=500 or t['cyclesPerSecond']<700000000:
        raise ValueError('Expected physical XODK 500 Hz')
    ctr=c['counters']
    if ctr['events']!=['DCU_LINES_IN','L2_LINES_IN'] or meta['seconds']<=0:
        raise ValueError('Select the cache counters')
    # The first delta starts before the first available timestamp.
    deltas=ctr['deltas'][1:]
    if not deltas or any(a<0 or b<0 for a,b in deltas):
        raise ValueError('Invalid delta')
    dcu,l2=map(sum,zip(*deltas))
    names=t['names']
    stacks=[[names[i] for i in stack] for stack in c['stacks']]
    leaves=Counter(stacks[i][0] for _,_,i in c['samples'] if stacks[i])
    result=dict(profile=meta['profile_sha256'],samples=meta['samples'],
                first_last_s=meta['seconds'],dcu_lines=dcu,l2_lines=l2,
                dcu_MiB_s=round(dcu*32/(1048576*meta['seconds']),2),
                l2_MiB_s=round(l2*32/(1048576*meta['seconds']),2))
    for key in ('xbox_inter_block','mpeg4_decode_block','ff_clear_blocks_sse','ff_simple_idct_add_mmx','mpeg4_decode_mb','memcpy'):
        result[key]=leaves[key]
    for k in ('copy ~HTTP ring','copy ~AVIO','copy ~socket','checksum','network protocol','lwIP memory','network API',
              'shared NIC','direct NIC IRQ','HTTP reader','disk reader'):
        result[k]=meta['groups'].get(k,{}).get('samples',0)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('paths',type=Path,nargs='+')
    args=p.parse_args()
    rows=[measure(path) for path in args.paths]
    with args.out.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
