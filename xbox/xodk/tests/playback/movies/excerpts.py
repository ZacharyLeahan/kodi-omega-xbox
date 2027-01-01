# SPDX-License-Identifier: GPL-2.0-or-later
"""Summarize the private paired Cam Link excerpts, retaining ambiguous and failed matches."""
from pathlib import Path
import argparse,csv,hashlib,json

def fingerprint(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def paired(base,receipt):
    item=json.loads((base/(receipt['label']+'.json')).read_text())
    if item['trace_sha256']!=receipt['trace'] or item['media']!=receipt['source_sha256']:
        raise ValueError('receipt mismatch')
    for i,(t,success) in enumerate(item['recorded']):
        stem=receipt['label']+('extra'+str(i) if i else '')
        path=base/(stem+'.mp4')
        match=path.with_suffix('.av.json')
        yield excerpt(stem,t,path,match,success)

def excerpt(stem,t,path,match,success):
    row=dict(recording=stem,request_s=t,sha256='',capture_frames='',max_gap_ms='',
             audio_gaps_ms='',sound_windows='',min_corr='',offset_span_ms='',mid80_span_ms='',
             picture_windows='',lead_p05_ms='',lead_median_ms='',lead_p95_ms='',review='capture unavailable')
    if not success:return row
    row['sha256']=fingerprint(path)
    if not match.exists():
        row['review']='unmatched'
        return row
    r=json.loads(match.read_text())
    audio=sorted(v[1] for v in r['audio'])
    n=len(audio)
    if n!=r['audio_windows'] or len(r['video'])!=r['video_windows'] or not n:
        raise ValueError('inconsistent window counts')
    span=round(1000*(audio[-1]-audio[0]),1)
    q=n//10
    mid=round(1000*(audio[n-1-q]-audio[q]),1)
    gaps=r['capture_audio_gaps_ms']
    warnings=[]
    # Review labels flag the quality of the *match*, never grade the movie.
    if r['max_capture_gap_ms']>20 or gaps:warnings.append('capture gaps')
    if n<35 or r['video_windows']<12:warnings.append('limited matches')
    if span>max(mid+80,120):warnings.append('ambiguous or discontinuous')
    if mid>20:warnings.append('moving offset')
    row.update(capture_frames=r['video_frames'],max_gap_ms=r['max_capture_gap_ms'],
               audio_gaps_ms=' '.join(map(str,gaps)) or 'none',sound_windows=n,
               min_corr=r['min_correlation'],offset_span_ms=span,mid80_span_ms=mid,
               picture_windows=r['video_windows'],lead_p05_ms=r['p05_video_lead_ms'],
               lead_median_ms=r['median_video_lead_ms'],lead_p95_ms=r['p95_video_lead_ms'],
               review=' + '.join(warnings) or 'consistent excerpt')
    return row

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('private',type=Path)
    p.add_argument('movies',type=Path)
    p.add_argument('out',type=Path)
    args=p.parse_args()
    with args.movies.open() as src:
        items=[row for m in csv.DictReader(src) for row in paired(args.private,m)]
    if len(set(r['recording'] for r in items))!=len(items):raise ValueError('duplicate capture')
    with args.out.open('x',newline='') as f:
        w=csv.DictWriter(f,fieldnames=items[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(items)
    for row in items:
        print(row['recording'],row['mid80_span_ms'],row['lead_median_ms'],row['review'])
