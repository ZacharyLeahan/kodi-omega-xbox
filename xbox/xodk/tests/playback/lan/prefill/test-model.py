# SPDX-License-Identifier: GPL-2.0-or-later
"""Self-contained consistency checks. No media or console needed."""
import random
import tempfile
from pathlib import Path
from model import MIB, Slot, solve, outage, results, strongest


def brute(room):
    return [max(-sum(room[i:j]) for j in range(i,len(room)+1))
            for i in range(len(room)+1)]


def close(a,b):
    assert abs(a-b)<1e-7,(a,b)


def test():
    rng=random.Random(58037)
    for _ in range(200):
        rows=[]
        for i in range(rng.randint(10,30)):
            # Include slack, long overloads, an exact equality and real link limits.
            busy=rng.randint(700,1100)
            rows.append(Slot(i,i+1,rng.randint(MIB//4,5*MIB),1000,min(1000,busy),busy))
        expected=[min(6.-s.mib, (1000-s.network)/46.) for s in rows]
        need, first, end, _, failures=solve(rows,rate=6)
        assert failures==sum(z < -s.mib-1e-8 for z,s in zip(expected,rows))
        for a,b in zip(need,brute(expected)):
            close(a,b)
        close(-sum(expected[first:end]),max(need))
        close(strongest(-z for z in expected)[0],max(need))
    for _ in range(80):
        rows=[Slot(i,i+1,int(MIB*rng.uniform(1,4)),1000,750,
                   400 if i<4 else rng.randint(860,1040)) for i in range(14)]
        room=[min(8.-s.mib,-s.gap/46.) for s in rows]
        for length in (1,2):
            peak,initial=0,0
            for i in range(4,len(rows)-length):
                options=room.copy()
                for j in range(i,i+length):
                    options[j]=-rows[j].mib
                need=brute(options)
                peak=max(peak,max(need))
                initial=max(initial,need[0])
            result=outage(rows,46.,8.,length)
            close(peak,result['extra_MiB'])
            assert (initial<1e-8)==result['reachable_from_empty']
    base=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
        dest=Path(temp)/'model'
        results(base,dest)
        for name in ('tiers','sintel','bounds','flat','outage'):
            p=name+'.csv'
            assert (dest/p).read_bytes()==(base/p).read_bytes(),p
    print('200 all-interval checks, 160 blackout sweeps, five saved outputs reproduced')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Keep validation assertions enabled')
    test()
