# SPDX-License-Identifier: GPL-2.0-or-later
"""Controller latency reader tests. No device or media required."""
from onsets import analyze, align

def rejects(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError('accepted invalid data')

def run():
    times=[i/60. for i in range(1080)]
    samples=[[i,t+.05,100+t] for i,t in enumerate(times)]
    seen=align(samples,times)
    rejects(lambda:align(samples[:-1],times))
    rejects(lambda:align(samples,times[:60]+times[61:]))
    rejects(lambda:align(samples[:80]+samples[81:],times[:-1]))
    rows=['open','seek68','seek13','pause','resume','stop']
    events=[(tag,100+3*k,100.02+3*k) for k,tag in enumerate(rows)]
    ids=[]
    for i in range(len(times)):
        part,step=divmod(i,180)
        if part==5 or step<30:
            ids.append(None)
        elif part==3:
            ids.append(2549)
        else:
            ids.append([0,12945,2475,0,2550][part]+(step-30)//2)
    result=analyze(times,seen,ids,events)
    assert [r['result'] for r in result]==['progress']*3+['held','progress','label gone']
    assert all(r['ack_ms']==20 and r['observed_ms']==500 for r in result if r['result']=='progress')
    wrong=ids.copy()
    wrong[210:360]=[12945]*150
    wrong[390:540]=[4000+i//2 for i in range(150)]
    bad=analyze(times,seen,wrong,events)
    assert all(r['result']=='unresolved' for r in bad[1:3])
    wrong[570:720]=range(150)
    bad=analyze(times,seen,wrong,events)
    assert all(r['result']=='unresolved' for r in bad[3:5])
    print('PASS onset, progress, pause, stale, wrong seek and timestamp alignment')

if __name__=='__main__':
    run()
