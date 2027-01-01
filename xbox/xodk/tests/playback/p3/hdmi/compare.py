# SPDX-License-Identifier: GPL-2.0-or-later
"""Camera sample matching for Computerphile 720p25, using a traced HDMI run as reference."""
from pathlib import Path
import argparse, csv, hashlib, json, os, re, shutil, struct, subprocess, sys
for var in ('OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[var]='1'
HERE=Path(__file__).resolve().parent

import numpy as np

def ffmpeg():
    return os.environ.get("FFMPEG") or shutil.which("ffmpeg") or "ffmpeg"

def media(prefix):
    if prefix.suffix.lower()=='.mp4':return prefix
    marker=prefix.with_name(prefix.name+'-capture.txt')
    path=Path(marker.read_text(encoding='utf-8-sig').strip().splitlines()[-1])
    return path if path.is_absolute() or path.is_file() else marker.parent/path

def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def draw_trace(prefix):
    path=prefix.with_suffix('.bin')
    if not path.exists():return None
    raw=path.read_bytes()
    packets,draws,_,_=struct.unpack_from('<4I',raw)
    if len(raw)!=16+32*(packets+draws):raise ValueError(f'Truncated trace {path.name}')
    records=np.array(list(struct.iter_unpack('<4i4I',raw[16+32*packets:])),dtype=np.int64)
    if draws==0 or np.any(records[:,0]%512) or np.any(np.diff(records[:,5])<0):
        raise ValueError(f'Unexpected draw PTS or clock in {path.name}')
    return records

class Clip:
    def __init__(self,prefix):
        self.prefix=prefix
        path=media(prefix)
        cmd=[ffmpeg(),'-nostdin','-hide_banner','-loglevel','info','-nostats','-threads','2',
             '-filter_threads','1','-i',path,'-map','0:v:0','-an','-vf',
             'showinfo=checksum=1,scale=192:108:flags=area,format=gray',
             '-fps_mode','passthrough','-f','rawvideo','-']
        p=subprocess.run(cmd,capture_output=True,check=True)
        log=p.stderr.decode(errors='replace')
        n,d=map(int,re.search(r'config in time_base:\s*(\d+)/(\d+)',log).groups())
        self.t=np.array(list(map(int,re.findall(r'\bpts:\s*(-?\d+)\s+pts_time:',log))))*n/d
        image=np.frombuffer(p.stdout,np.uint8).reshape(-1,108,192)
        if len(image)!=len(self.t) or np.any(np.diff(self.t)<=0):
            raise ValueError('Decoded frame count or PTS mismatch')
        sums=np.array(re.findall(r'\bchecksum:([0-9A-F]+)\s+plane_checksum:\[([^]]+)\]',log))
        if len(sums)!=len(image):raise ValueError('Missing plane checksums')
        self.same=np.r_[False,np.all(sums[:-1]==sums[1:],axis=1)]
        self.gaps=np.r_[False,np.diff(self.t)>1.5/60]
        # Avoid dashboard notification fade, overscan edges and black borders.
        roi=image[:,26:103,6:186].reshape(len(image),-1)
        jump=abs(np.diff(roi[:360].astype('int16'),axis=0)).mean(axis=1)
        self.onset=start=int(jump.argmax()+1)
        if jump[start-1]<70 or roi[start-1].mean()>25 or roi[start].mean()<80:
            raise ValueError('Expected the first cut from black to the speaker in the first six seconds')
        self.change=np.zeros(len(roi),dtype=np.int64)
        for i in range(1,len(roi),120):
            delta=abs(np.diff(roi[i-1:i+120].astype('int16'),axis=0))
            self.change[i:i+120]=(delta>=16).sum(axis=1)
        self.k=np.flatnonzero((np.arange(len(roi))>=start)&(self.change>=3))
        self.ends=np.r_[self.k[1:],len(roi)]
        self.groups=np.stack([roi[i:j].mean(axis=0,dtype='float32') for i,j in zip(self.k,self.ends)])-128
        self.draws=draw_trace(prefix)
        self.metadata=dict(label=prefix.stem,file=path.name,sha256=digest(path),audio='Audio:' in log,
                           samples=len(roi),first_visible_sample=start,first_visible_pts_s=self.t[start],
                           last_saved_pts_s=self.t[-1],largest_pts_gap_ms=round(float(np.diff(self.t).max()*1000),5),
                           pts_gaps_over_25ms=int(self.gaps.sum()),picture_runs=len(self.groups),
                           active_samples=len(roi)-start,adjacent_identical_checksums=int(self.same[start:].sum()),
                           threshold_sensitivity={str(v):int(np.sum(self.change[start:]>=v)) for v in [1,2,3,4,5]})
        if self.draws is not None:
            self.metadata['trace_sha256']=digest(prefix.with_suffix('.bin'))

def distances(query,reference):
    # Compare every query run against every reference run. No temporal preference.
    return np.maximum(0,((query*query).sum(1)[:,None]+(reference*reference).sum(1)[None,:]-
                           2*(query@reference.T))/query.shape[1])

def associate(query,reference):
    costs=distances(query,reference)
    ordered=np.argsort(costs,axis=1)
    nearest=ordered[:,0]
    mse=costs[np.arange(len(query)),nearest]
    second=costs[np.arange(len(query)),ordered[:,1]]
    gap=(second-mse)/np.maximum(.01,mse)
    accepted=(mse<=4)&(gap>=.15)
    return nearest,mse,gap,accepted

def timing(clip,ids,accepted):
    trace=clip.draws
    residual=np.full(len(ids),np.nan)
    if trace is None:return residual,{}
    # This is a consistency check against draw completion, not an assertion
    # of zero queueing between draw and HDMI. Subtract the startup offset.
    lookup={int(r[0]//512):(j,r[5]) for j,r in enumerate(trace)}
    for i,ident in enumerate(ids):
        if accepted[i] and int(ident) in lookup:
            j,ms=lookup[int(ident)]
            residual[i]=1000*(clip.t[clip.k[i]]-clip.t[clip.onset])-(ms-trace[0,5])
    ok=np.isfinite(residual)
    if not ok.any():return residual,{'timed_runs':0}
    err=residual[ok]
    return residual,dict(timed_runs=int(ok.sum()),draw_completion_residual_ms=
        [round(float(v),3) for v in np.percentile(err,[0,50,100])],
        abs_over_two_capture_intervals=int((abs(err)>1000/30).sum()))

def analyze(clip,ref,dest):
    isref=clip is ref
    if isref:
        ids=np.arange(len(ref.k))
        mse=np.zeros(len(ids))
        gap=np.zeros(len(ids))
        trusted=np.ones(len(ids),bool)
    else:
        ids,mse,gap,trusted=associate(clip.groups,ref.groups)
    residual,audit=timing(clip,ids,trusted)
    if isref and (audit.get('timed_runs')!=len(ids) or audit['abs_over_two_capture_intervals']):
        raise ValueError('Reference run count or timing failed the independent trace check')
    valid=np.flatnonzero(trusted)
    if not len(valid):raise ValueError('No defensible image matches')
    missing=np.setdiff1d(np.arange(ids[valid].min(),ids[valid].max()+1),ids[valid])
    visible=ids[valid]
    duplicate=int(len(visible)-len(set(visible)))
    backwards=int((np.diff(visible)<0).sum())
    # Use the first and last accepted picture transitions. Exclude the
    # unknown tail after the final transition. Do not fill holes in IDs.
    lo,hi=valid[0],valid[-1]
    interval=float(clip.t[clip.k[hi]]-clip.t[clip.k[lo]])
    if interval<=0:raise ValueError('Insufficient overlap')
    first,last=int(ids[lo]),int(ids[hi])
    unique=int(len(np.unique(visible)))
    rates=dict(source_progress_fps=round((last-first)/interval,5),
               matched_unique_fps=round((unique-1)/interval,5),
               source_speed=round((last-first)/(interval*25),5))
    if backwards:rates={}
    info=dict(clip.metadata,reference=ref.prefix.stem,source_fps=25,**audit,
              accepted_runs=int(trusted.sum()),ambiguous_or_outside_reference=int((~trusted).sum()),
              unmatched_within_overlap=int((~trusted[lo:hi+1]).sum()),
              unique_picture_ids=unique,duplicate_run_ids=duplicate,backward_matches=backwards,
              unobserved_ids_in_span=missing.tolist(),first_id=first,last_id=last,
              first_match_sample=int(clip.k[lo]),last_match_sample=int(clip.k[hi]),
              matched_span_seconds=round(interval,6),**rates,
              additional_samples_in_matched_runs=int((clip.ends[trusted]-clip.k[trusted]-1).sum()),
              longest_matched_run_samples=int((clip.ends[trusted]-clip.k[trusted]).max()),
              weakest_margin=None if isref else round(float(gap[trusted].min()),3),
              max_mse=None if isref else round(float(mse[trusted].max()),3))
    dest.mkdir(parents=True,exist_ok=True)
    out=dest/clip.prefix.stem
    out.with_suffix('.json').write_text(json.dumps(info,indent=2)+'\n')
    with out.with_suffix('.csv').open('w',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['saved_sample','saved_pts_s','same_plane_checksums','saved_pts_gap',
            'changed_pixels','run','status','matched_source_frame','source_pts','match_mse',
            'relative_margin','draw_end_residual_ms'])
        for i in range(len(clip.t)):
            j=int(np.searchsorted(clip.k,i,side='right')-1)
            fields=[i,f'{clip.t[i]:.7f}',int(clip.same[i]),int(clip.gaps[i]),clip.change[i]]
            if j<0:writer.writerow(fields+['','pre-roll','','','','','']);continue
            identified=bool(trusted[j])
            primary=clip.k[j]==i
            status=('onset' if primary else 'same picture') if identified else 'ambiguous or outside'
            writer.writerow(fields+[j,status,ids[j] if identified else '',512*ids[j] if identified else '',
                '' if isref else f'{mse[j]:.5f}','' if isref else f'{gap[j]:.5f}',
                f'{residual[j]:.4f}' if np.isfinite(residual[j]) and primary else ''])
    print(json.dumps(info),flush=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--reference',type=Path,required=True)
    ap.add_argument('--out',type=Path,default=HERE/'evidence')
    ap.add_argument('clips',type=Path,nargs='*')
    args=ap.parse_args()
    ref=Clip(args.reference)
    trace=ref.draws
    if trace is None or not np.array_equal(trace[:len(ref.k),0],np.arange(len(ref.k))*512):
        raise SystemExit('Need a contiguous 25 fps reference trace starting at PTS zero')
    if ref.gaps.any():raise SystemExit('Reference has a saved-file PTS gap')
    analyze(ref,ref,args.out)
    for prefix in args.clips:
        analyze(Clip(prefix),ref,args.out)
if __name__=='__main__':main()
