# SPDX-License-Identifier: GPL-2.0-or-later
"""Clocked 30-picture windows immediately following an interactive seek."""
import csv,hashlib,argparse,json
from collections import Counter
from pathlib import Path

def inspect(folder, actions):
    for row in csv.DictReader(actions.open()):
        if not row['action'].startswith('seek'):
            continue
        p=folder/(row['label']+'.csv')
        meta=json.loads(p.with_suffix('.json').read_text())
        if meta['digest']!=row['recording'] or row['result']!='progress':
            raise ValueError('wrong recording or no target')
        ids=[int(r['read']) if r['accepted']=='1' else None for r in csv.DictReader(p.open())]
        target=int(row['first_id'])
        index=ids.index(target)
        holds=[]
        for expected in range(target,target+30):
            if index==len(ids) or ids[index]!=expected:
                raise ValueError('unreadable first second')
            j=index+1
            while j<len(ids) and ids[j]==expected:
                j+=1
            if expected<target+29:
                holds.append(j-index)
            index=j
        yield dict(label=row['label'],image=row['xbe'],capture=row['recording'],seek=row['action'],
                   observed_ms=row['observed_ms'],first_id=target,offset_ms=row['error_ms'],
                   nominal=holds.count(2),max_hold=max(holds),
                   holds=' '.join(f'{k}x{v}' for k,v in sorted(Counter(holds).items())))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('pairs',nargs='+',help='label directory,action results CSV')
    a=p.parse_args()
    rows=[row for s in a.pairs for row in inspect(*map(Path,s.split(',')))]
    with a.out.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    for r in rows:print(r['label'],r['seek'],r['observed_ms'],r['holds'])
