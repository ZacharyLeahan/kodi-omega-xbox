# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline saved-sample and trace comparison. For the measured 24/25 fps sources only."""
from compare import ffmpeg,digest,media,draw_trace,associate,distances
from pathlib import Path
import numpy as np
import re,subprocess,json,csv,argparse
w=Path(__file__).resolve().parent

def read(prefix):
    f=media(prefix)
    sha=digest(f)
    cache=w/('features-'+sha[:18]+'.npz')
    if cache.exists():
        data=np.load(cache)
        return data['roi'],data['t'],sha
    cmd=[ffmpeg(),'-nostdin','-hide_banner','-loglevel','info','-nostats','-threads','2',
         '-filter_threads','1','-i',f,'-map','0:v:0','-an','-vf',
         'showinfo=checksum=0,scale=192:108:flags=area,format=gray',
         '-fps_mode','passthrough','-f','rawvideo','-']
    p=subprocess.run(cmd,capture_output=True,check=True)
    log=p.stderr.decode(errors='replace')
    n,d=map(int,re.search(r'config in time_base:\s*(\d+)/(\d+)',log).groups())
    t=np.array(list(map(int,re.findall(r'\bpts:\s*(-?\d+)\s+pts_time:',log))))*n/d
    roi=np.frombuffer(p.stdout,np.uint8).reshape(-1,108,192)[:,26:103,6:186].reshape(len(t),-1)
    assert np.all(np.diff(t)>0)
    np.savez(cache,roi=roi,t=t)
    return roi,t,sha

def changes(x,fps):
    strong=np.zeros(len(x),int)
    jump=np.zeros(len(x))
    for i in range(1,len(x),100):
        v=abs(np.diff(x[i-1:i+100].astype('i2'),axis=0))
        strong[i:i+100]=(v>=16).sum(axis=1)
        jump[i:i+100]=v.mean(axis=1)
    bright=np.r_[0.,abs(np.diff(x.mean(axis=1)))]
    active=strong>=3
    if fps==24:
        # Early sky fade in Big Buck Bunny changes nearly uniformly.
        active|=(bright>.6)&(np.arange(len(x))<260)
    cuts=np.flatnonzero(jump>20)
    return np.flatnonzero(active),cuts,strong,jump

def alignment(expected,observed):
    # Longest time-consistent ordered pairing, allowing both types of gaps.
    # Missed observations receive no credit. Reject residuals beyond 2.5 sample intervals.
    scores=np.zeros((len(expected)+1,len(observed)+1))
    for i,stamp in enumerate(expected):
        distance=abs(observed-stamp)
        reward=np.where(distance<=2.5,10-distance**2,-100)
        row=np.maximum(scores[i,1:],scores[i,:-1]+reward)
        scores[i+1,1:]=np.maximum.accumulate(row)
    i,j=len(expected),len(observed)
    result=np.full(j,-1)
    while i and j:
        if scores[i,j]==scores[i-1,j]:i-=1
        elif scores[i,j]==scores[i,j-1]:j-=1
        else:
            i-=1;j-=1;result[j]=i
    return result

def runs(l):
    if not len(l):return []
    z=np.asarray(l)
    return [[int(c[0]),int(c[-1])] for c in np.split(z,np.where(np.diff(z)!=1)[0]+1)]

class Sample:
    def __init__(self,prefix,fps):
        self.prefix=prefix
        self.trace=draw_trace(prefix)
        self.fps=fps
        x,self.t,self.sha=read(prefix)
        obs,cuts,self.strength,jump=changes(x,fps)
        if fps==25:
            i=int(jump[:360].argmax())
            if jump[i]<60:raise ValueError('No strong Computerphile opening cut')
            anchor_id,anchor_sample=0,i
            begin=i
        else:
            # First hard cut after the sky sequence lands on I picture 285.
            post=cuts[cuts>420]
            if len(post)<1:raise ValueError('Need the first hard cut after the sky sequence')
            anchor_id,anchor_sample=285,int(post[0])
            begin=int(cuts[0]+1)
        self.k=obs[obs>=begin]
        self.ends=np.r_[self.k[1:],len(x)]
        self.images=np.stack([x[i:j].mean(axis=0,dtype='f') for i,j in zip(self.k,self.ends)])-128
        self.info=dict(label=prefix.name,saved_file=media(prefix).name,sha256=self.sha,
            source_fps=fps,samples=len(x),last_saved_pts_s=float(self.t[-1]),
            saved_pts_gaps=int((np.diff(self.t)>.025).sum()),max_pts_gap_ms=round(float(np.diff(self.t).max()*1000),4),
            visual_runs=len(self.k),hard_cuts=[int(j) for j in cuts])
        if self.trace is not None:
            r=self.trace
            assert np.array_equal(r[:,0],np.arange(len(r))*512)
            assert r[anchor_id,3]==1
            delta=(r[:,5]-r[anchor_id,5])*.06
            # Estimate common phase by nearest observations in moving portions.
            times=self.t[self.k]*60
            offset=self.t[anchor_sample]*60
            pred=delta+offset
            pivot=int(np.flatnonzero(self.k==anchor_sample)[0])
            def align(pred,times):
                before=alignment(pred[:anchor_id],times[:pivot])
                after=alignment(pred[anchor_id+1:],times[pivot+1:])
                after[after>=0]+=anchor_id+1
                return np.r_[before,anchor_id,after]
            for _ in range(2):
                chosen=align(pred,times)
                yes=chosen>=0
                offset=np.median(times[yes]-delta[chosen[yes]])
                pred=delta+offset
            self.id=align(pred,times)
            ok=self.id>=0
            self.err=np.full(len(times),np.nan)
            self.err[ok]=(times[ok]-pred[self.id[ok]])*1000/60
            self.info.update(trace_sha256=digest(prefix.with_suffix('.bin')),
                anchor=[anchor_id,anchor_sample],adjusted_origin_sample=round(float(offset+delta[0]),3),
                anchored=int(ok.sum()),residual_ms_min_median_max=[round(float(v),3) for v in np.percentile(self.err[ok],[0,50,100])])
            assert self.id[np.flatnonzero(self.k==anchor_sample)[0]]==anchor_id

def report(s,ref,out):
    if s is ref:
        ids=s.id;ok=ids>=0
        err=gap=None
    else:
        mask=ref.id>=0
        near,err,gap,ok=associate(s.images,ref.images[mask])
        ids=ref.id[mask][near]
        s.info.update(max_accepted_mse=round(float(err[ok].max()),4) if ok.any() else None,
                      min_margin=round(float(gap[ok].min()),4) if ok.any() else None)
        if s.trace is not None:
            common=ok&(s.id>=0)
            s.info.update(checkable_trace_ids=int(common.sum()),
                          independent_trace_disagreements=int((s.id[common]!=ids[common]).sum()))
    if not ok.any():raise ValueError('No defensible matches. Confirm same source and video settings.')
    hits=ids[ok]
    first,last=np.where(ok)[0][[0,-1]]
    elapsed=s.t[s.k[last]]-s.t[s.k[first]]
    info=s.info
    info.update(reference=ref.prefix.name,first_id=int(hits[0]),last_id=int(hits[-1]),
                first_saved_sample=int(s.k[first]),last_saved_sample=int(s.k[last]),
                elapsed_s=round(float(elapsed),6),accepted_runs=int(ok.sum()),
                unassigned_runs=int((~ok).sum()),matched_unique_ids=len(np.unique(hits)),
                nonmonotone=int(np.count_nonzero(np.diff(hits)<0)),
                repeat_ids=int(len(hits)-len(np.unique(hits))),
                additional_saved_samples_in_identified_runs=int(np.sum((s.ends-s.k-1)[ok])),
                unresolved_in_span=runs(np.setdiff1d(np.arange(hits[0],hits[-1]+1),hits)))
    if info['nonmonotone']==0:
        info['progress_fps']=round(float((hits[-1]-hits[0])/elapsed),5)
        info['observed_unique_fps']=round(float((len(np.unique(hits))-1)/elapsed),5)
    # Explicitly compare the same pieces even when one recording is shorter.
    # These comparison windows never fill in an unobserved source ID.
    windows=([(0,399),(0,548),(0,584),(648,1216),(0,1216),(0,1381)]
             if s.fps==25 else [(72,213),(72,285),(285,378),(285,500),(285,553)])
    marks=[]
    for first_id,last_id in windows:
        begin=np.flatnonzero(ok&(ids==first_id))
        finish=np.flatnonzero(ok&(ids==last_id))
        if len(begin)!=1 or len(finish)!=1:continue
        a,b=begin[0],finish[0]
        if a>=b:continue
        observed=ids[a:b+1][ok[a:b+1]]
        if np.any(np.diff(observed)<0):continue
        span=s.t[s.k[b]]-s.t[s.k[a]]
        recognized=len(np.unique(observed))
        marks.append(dict(start=first_id,stop=last_id,unique_images=recognized,
            unresolved=last_id-first_id+1-recognized,first_cam=int(s.k[a]),last_cam=int(s.k[b]),
            duration_s=round(float(span),6),progress_fps=round(float((last_id-first_id)/span),5),
            visible_fps=round(float((recognized-1)/span),5)))
    info['windows']=marks
    print(json.dumps(info),flush=True)
    out.mkdir(parents=True,exist_ok=True)
    path=out/s.prefix.name
    path.with_suffix('.json').write_text(json.dumps(info,indent=2)+'\n')
    with path.with_suffix('.csv').open('w',newline='') as stream:
        wr=csv.writer(stream,lineterminator='\n')
        wr.writerow(['saved_sample','saved_pts_s','status','matched_source_frame','run_samples','changed_pixels','mse','runnerup_margin','trace_id','residual_ms'])
        for j,c in enumerate(s.k):
            wr.writerow([c,f'{s.t[c]:.7f}','onset' if ok[j] else 'ambiguous or outside',ids[j] if ok[j] else '',
                       s.ends[j]-c,s.strength[c],f'{err[j]:.5f}' if err is not None else '',
                       f'{gap[j]:.5f}' if gap is not None else '',
                       s.id[j] if s.trace is not None and s.id[j]>=0 else '',
                       f'{s.err[j]:.4f}' if s.trace is not None and s.id[j]>=0 else ''])
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--fps',choices=(24,25),type=int,required=True)
    ap.add_argument('--reference',type=Path,required=True)
    ap.add_argument('--out',type=Path,default=w/'evidence'/'fusion')
    ap.add_argument('clips',type=Path,nargs='*')
    args=ap.parse_args()
    ref=Sample(args.reference,args.fps)
    if ref.trace is None:raise SystemExit('Reference needs a matching .bin draw trace')
    report(ref,ref,args.out)
    for prefix in args.clips:
        report(Sample(prefix,args.fps),ref,args.out)
