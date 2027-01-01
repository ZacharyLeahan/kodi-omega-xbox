# SPDX-License-Identifier: GPL-2.0-or-later
"""Request to observable Cam Link picture. Never infer a frame from the seek ACK."""
from pathlib import Path
import argparse, csv, hashlib, json

def require(test, message):
    if not test:
        raise ValueError(message)

def align(samples, times):
    # showinfo is before the MP4 duration cut, so allow a few discarded tail frames.
    n=len(times)
    require(n>2 and len(samples)>=n, 'missing showinfo samples')
    require(all(idx==i for i,(idx,_,_) in enumerate(samples)), 'showinfo numbering')
    require(all(b[2]>=a[2] and b[1]>a[1] for a,b in zip(samples,samples[1:])), 'sample order')
    shifts=[samples[i][1]-t for i,t in enumerate(times)]
    require(max(shifts)-min(shifts)<.003, 'encoded and observer PTS disagree')
    return [s[2] for s in samples[:n]]

def analyze(times, seen, ids, events):
    require(len(seen)==len(ids)==len(times), 'different observation counts')
    out=[]
    for k,(tag,request,ack) in enumerate(events):
        end=events[k+1][1] if k+1<len(events) else seen[-1]
        require(request<=ack<end, 'overlapping requests')
        if tag not in ('open','pause','resume','stop') and not tag.startswith('seek'):
            raise ValueError('unexpected event')
        indexes=[i for i,t in enumerate(seen) if request<=t<end]
        require(len(indexes)>30, 'insufficient observation interval')
        usable=[i for i in indexes if ids[i] is not None]
        row=dict(event=k,action=tag,ack_ms=round(1000*(ack-request),1),target_s='',first_id='',
                 observed_ms='',error_ms='',advanced='',unreadable=len(indexes)-len(usable),
                 max_camera_gap_ms=round(1000*max(times[i+1]-times[i] for i in indexes[:-1]),2),
                 result='unresolved')
        out.append(row)
        if tag=='stop':
            # Absence of labels alone cannot prove that the app stopped or returned to the menu.
            if not any(seen[i]>end-.50 for i in usable):
                row['result']='label gone'
            continue
        if not usable:
            continue
        if tag=='pause':
            tail=[ids[i] for i in usable if seen[i]>end-.8]
            if len(tail)>=30 and len(set(tail))==1:
                row['result']='held'
                row['first_id']=tail[0]
            continue
        if tag=='resume':
            if not out[:-1] or out[-2]['result']!='held':
                continue
            lo=out[-2]['first_id']+1
            hi=lo+3
            target=lo/30
        else:
            target=0. if tag=='open' else float(tag[4:])*19037/3000.
            row['target_s']=round(target,4)
            lo,hi=30*target-2,30*target+2
        hit=next((i for i in usable if lo<=ids[i]<=hi),None)
        if hit is None:
            continue
        # Reject a chance glyph or a frozen stale preview as proof of progress.
        after=[i for i in usable if seen[hit]<=seen[i]<=seen[hit]+1.]
        inc=[ids[b]-ids[a] for a,b in zip(after,after[1:])]
        if not inc or any(d<0 or d>3 for d in inc) or not 20<=sum(inc)<=35:
            continue
        row.update(observed_ms=round((seen[hit]-request)*1000,1),
                   first_id=ids[hit],error_ms=round((ids[hit]/30-target)*1000,1),
                   advanced=sum(inc),result='progress')
    return out

def evaluate(capture,labels):
    from pairdigits import packet_times
    path=capture.with_suffix('.actions')
    log=json.loads(path.read_text())
    with capture.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    meta=json.loads((labels/(capture.stem+'.json')).read_text())
    require(digest==meta['digest']==log['capture'] and log['camera'], 'capture mismatch')
    donors = {'B3': '50059822588ea4d44d867676d9e1d976f9471f76954a8c926a6d6f811dd11beb',
              'B5': 'c46b2964e4aa3bb5121ec1db4d41d71f69fff7c674be06077eae40afa52e9b09'}
    require(log['file'] in ('LB3', 'NB3', 'LB5', 'NB5') and
            log['source_sha256'] == donors[log['file'][1:]], 'wrong reference')
    times,_,_,gaps=packet_times(capture)
    seen=align(log['sample'],times)
    with (labels/(capture.stem+'.csv')).open(newline='') as f:
        raw=list(csv.DictReader(f))
    require(all(int(row['sample'])==i for i,row in enumerate(raw)),'label order')
    ids=[int(r['read']) if int(r['accepted']) else None for r in raw]
    rows=analyze(times,seen,ids,log['events'])
    for row in rows:
        yield dict(label=capture.stem,source=log['file'],xbe=log['xbe'],recording=digest,
                   audio_gaps_ms=' '.join(map(str,gaps)) or 'none', **row)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('labels',type=Path)
    p.add_argument('recording',type=Path,nargs='+')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    rows=[r for rec in a.recording for r in evaluate(rec,a.labels)]
    with a.out.open('x',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)
    for r in rows:
        print(r['label'],r['action'],r['ack_ms'],r['observed_ms'],r['first_id'],r['result'])
