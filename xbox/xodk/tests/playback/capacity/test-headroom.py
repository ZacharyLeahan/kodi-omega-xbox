# SPDX-License-Identifier: GPL-2.0-or-later
from headroom import debt,multiplier,describe
import random
rng=random.Random(733)
for n in range(1,31):
    for _ in range(8):
        work=[rng.randint(5,119) for i in range(n)]
        fps=rng.choice([24,25])
        period=1000/fps
        spans=[(sum(work[i:j]),j-i) for i in range(n) for j in range(i+1,n+1)]
        for extra in (0.,2.,4.):
            row=describe(work,fps,extra)
            peak=max(0.,max(t-k*(period-extra) for t,k in spans))
            assert abs(peak-row['peak_ms'])<=.000501
            for q in (6,10,12,24,48):
                exact=max(1.,max(t/(k*(period-extra)+q*period) for t,k in spans))
                if q==10 and exact>1:
                    i,j=row['q10_start'],row['q10_end_exclusive']
                    assert abs(sum(work[i:j])/((j-i)*(period-extra)+q*period)-exact)<1.e-7
                assert abs(100*(exact-1)-row['gain_pct_q'+str(q)])<=.000501
assert debt([20,20,70,60,12],40)==(50.,2,4)
assert multiplier([40,40,80],40,1)==1
assert multiplier([40,40,80],40,0)==2
print('PASS 720 trace/overhead combinations against exhaustive interval search')
