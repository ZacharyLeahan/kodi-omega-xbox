# SPDX-License-Identifier: GPL-2.0-or-later
"""Match saved, silent Cam Link recordings to traced bankFusion24/25 HDMI references."""
import argparse, csv, json, math, re, subprocess, sys
from pathlib import Path

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'hdmi'))
import fusion
from fusion import np, ffmpeg, media, Sample

# Keep all writes local. The shared replay code normally caches beside itself.
fusion.w=Path.cwd()/'cache'
WINDOWS={
    25:[(0,399),(0,548),(0,582),(0,584),(648,1216),(0,1216),(0,1381),(0,1432)],
    24:[(72,213),(72,285),(285,378),(285,500),(285,553)]}

def prefix(path):
    return path.with_name(path.name.removesuffix('-capture.txt'))

def probe(clip):
    cmd=[ffmpeg(),'-nostdin','-v','info','-hide_banner','-copyts','-threads','1',
         '-i',media(clip.prefix),'-map','0:v:0','-vf','showinfo=checksum=0',
         '-frames:v','1','-an','-f','null','-']
    log=subprocess.run(cmd,capture_output=True,check=True).stderr.decode(errors='replace')
    n,d=map(int,re.search(r'config in time_base:\s*(\d+)/(\d+)',log).groups())
    fmt=re.search(r'\bn:\s*0\s+pts:\s*(-?\d+).*?\bfmt:(\w+).*?\bs:(\d+)x(\d+)',log)
    if not fmt or fmt.groups()!=('0','yuv420p','1280','720'):
        raise ValueError('Expected 1280x720 yuv420p beginning at PTS 0')
    if len(clip.t)<2 or not np.all(np.diff(clip.t)>0):
        raise ValueError('PTS must be strictly increasing')
    ticks=np.rint(clip.t*d/n).astype('i8')
    delta,count=np.unique(np.diff(ticks),return_counts=True)
    if not 59.5<d/n/np.median(np.diff(ticks))<60.5:
        raise ValueError('Expected a ~60 Hz Cam Link recording')
    return dict(**clip.info,video='1280x720 yuv420p',audio='Audio:' in log,
                color=re.search(r'color_range:.*',log)[0].strip(),time_base=f'{n}/{d}',
                first_pts_ticks=int(ticks[0]),last_pts_ticks=int(ticks[-1]),
                pts_delta_histogram={str(k):int(v) for k,v in zip(delta,count)})

def centered(x):
    z=x-x.mean(1,keepdims=True)
    z/=np.maximum(1e-4,np.sqrt((z*z).mean(1,keepdims=True)))
    return z

def match(s,r):
    # Exhaustive search. No ordering assumption, matching by content alone.
    # Include unlabelled reference images as competing matches.
    a,b=s.images,r.images
    corr=(centered(a)@centered(b).T)/a.shape[1]
    near=corr.argmax(1)
    best=corr.max(1)
    second=np.partition(corr,-2,axis=1)[:,-2]
    margin=(best-second)/np.maximum(1e-6,1-best)
    mutual=(corr.argmax(0)[near]==np.arange(len(near)))
    raw=((a-b[near])**2).mean(1)
    ids=r.id[near]
    valid=(ids>=0)&mutual&(raw<=16)&(margin>=.15)
    return near,ids,raw,best,margin,mutual,valid

def span(s,ids,ok,i,j):
    first=np.flatnonzero(ok&(ids==i))
    last=np.flatnonzero(ok&(ids==j))
    if len(first)!=1 or len(last)!=1 or first[0]>=last[0]:return None
    a,b=int(first[0]),int(last[0])
    choose=np.flatnonzero(ok[a:b+1])+a
    visible=ids[choose]
    if np.any(np.diff(visible)<=0):return None
    k,l=int(s.k[a]),int(s.k[b])
    duration=s.t[l]-s.t[k]
    unobserved=np.setdiff1d(np.arange(i,j+1),visible)
    changes=np.diff(s.k[a:b+1])
    holds,counts=np.unique(changes,return_counts=True)
    return dict(start=int(i),stop=int(j),first_cam=k,last_cam=l,
        first_pts_s=round(float(s.t[k]),7),last_pts_s=round(float(s.t[l]),7),
        duration_s=round(float(duration),7),candidate_onsets=b-a+1,
        held_sample_counts={str(k):int(v) for k,v in zip(holds,counts)},
        unique_images=len(visible),unresolved=len(unobserved),
        missing_ranges=fusion.runs(unobserved),
        progress_fps=round(float((j-i)/duration),5),
        visible_fps=round(float((len(visible)-1)/duration),5))

def frames(s,rows):
    # One decoded native-size sample near the middle of each selected run.
    which=((s.k[rows]+s.ends[rows]-1)//2).astype(int)
    order=np.argsort(which)
    if len(np.unique(which))!=len(which):raise ValueError('Repeated sample selection')
    vf='select='+'+'.join(f'eq(n\\,{idx})' for idx in which[order])
    cmd=[ffmpeg(),'-nostdin','-hide_banner','-v','error','-threads','2','-filter_threads','1',
         '-i',media(s.prefix),'-map','0:v:0','-an','-vf',vf,'-fps_mode','passthrough',
         '-frames:v',str(len(which)),'-pix_fmt','yuv420p','-f','rawvideo','-']
    raw=np.frombuffer(subprocess.check_output(cmd),np.uint8).reshape(len(rows),1280*720*3//2)
    return which,raw[np.argsort(order)]

def planes(frame):
    # Avoid upper status notifications and screen edges. Crop to whole 8x8 blocks.
    n=1280*720
    yield frame[:n].reshape(720,1280)[176:688,48:1232]
    for c in [0,1]:
        yield frame[n+c*n//4:n+(c+1)*n//4].reshape(360,640)[88:344,24:616]

def stats(x,y):
    # Full sampled code values, no gain or offset correction. Block SSIM uses
    # non-overlapping 8x8 windows and population moments.
    def blocks(a):
        h,w=a.shape
        return a.reshape(h//8,8,w//8,8).transpose(0,2,1,3).reshape(-1,64).astype('f8')
    a,b=blocks(x),blocks(y)
    ma,mb=a.mean(1),b.mean(1)
    aa,bb=a-ma[:,None],b-mb[:,None]
    var=(aa*aa+bb*bb).mean(1)
    cov=(aa*bb).mean(1)
    ssim=((2*ma*mb+6.5025)/(ma*ma+mb*mb+6.5025))*((2*cov+58.5225)/(var+58.5225))
    err=b-a
    return (float(err.mean()),float(abs(err).mean()),float((err*err).mean()),float(ssim.mean()))

def quality(s,r,ok,near,n,path,source_ids=None):
    good=np.flatnonzero(ok)
    if n<=0 or len(good)<2:return None
    if source_ids is None:
        picked=good[np.linspace(0,len(good)-1,min(len(good),n),dtype=int)]
    else:
        picked=good[np.isin(r.id[near[good]],source_ids)]
        if not len(picked):return None
    src,a=frames(r,near[picked])
    dst,b=frames(s,picked)
    data=np.array([[stats(x,y) for x,y in zip(planes(u),planes(v))] for u,v in zip(a,b)])
    with path.open('w',newline='') as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow(['source_id','reference_sample','query_sample']+
                    [c+'_'+k for c in 'YUV' for k in ('bias','mae','mse','ssim8')])
        for ix,j in enumerate(picked):
            wr.writerow([r.id[near[j]],src[ix],dst[ix],*np.round(data[ix].reshape(-1),7)])
    result=dict(pictures=len(picked),roi_xywh=[48,176,1184,512],
                comparison='native capture samples against matched recorded reference')
    for k,c in enumerate('YUV'):
        bias,mae,mse,ssim=data[:,k].mean(0)
        result[c]=dict(bias=round(float(bias),5),mae=round(float(mae),5),
            psnr_db=round(10*math.log10(255**2/mse),4) if mse else None,
            ssim8=round(float(ssim),6),min_ssim8=round(float(data[:,k,3].min()),6))
    return result

def audit(s,r,n,out,quality_ids=None):
    info=probe(s)
    near,ids,raw,best,margin,mutual,valid=match(s,r)
    ok=valid&(best>=.998)
    if ok.sum()<16:raise ValueError('Too few mutual matches. Verify source, resolution and reference')
    hits=ids[ok]
    path=out/s.prefix.stem
    info.update(reference=r.prefix.name,reference_sha256=r.sha,
                matched_unique_ids=len(np.unique(hits)),unassigned_runs=int((~ok).sum()),
                nonmonotone=int((np.diff(hits)<=0).sum()),
                median_thumbnail_correlation=round(float(np.median(best[ok])),6),
                median_thumbnail_mse=round(float(np.median(raw[ok])),5),
                sensitivity={str(t):int(np.sum(valid&(best>=t))) for t in (.998,.99875,.999)},
                whole_overlap=span(s,ids,ok,hits[0],hits[-1]),
                windows=[w for i,j in WINDOWS[s.fps] if (w:=span(s,ids,ok,i,j))],
                quality=quality(s,r,ok,near,n,path.with_suffix('.quality.csv'),quality_ids))
    if s.trace is not None:
        common=ok&(s.id>=0)
        conflicting=common&(s.id!=ids)
        info.update(checkable_trace_ids=int(common.sum()),
                    independent_trace_disagreements=int(conflicting.sum()),
                    differing_ids_image_vs_trace=np.column_stack([ids[conflicting],s.id[conflicting]]).tolist())
    with path.with_suffix('.csv').open('w',newline='') as f:
        wr=csv.writer(f,lineterminator='\n')
        wr.writerow(['sample','pts_s','run_length','accepted_id','nearest_id','reference_sample',
                     'raw_mse','correlation','relative_margin','mutual','changed_pixels',
                     'reference_residual_ms','query_trace_id'])
        for j,k in enumerate(s.k):
            wr.writerow([k,f'{s.t[k]:.7f}',s.ends[j]-k,ids[j] if ok[j] else '',
                         ids[j],r.k[near[j]],f'{raw[j]:.5f}',f'{best[j]:.7f}',
                         f'{margin[j]:.5f}',int(mutual[j]),s.strength[k],
                         f'{r.err[near[j]]:.4f}' if ids[j]>=0 else '',
                         s.id[j] if s.trace is not None and s.id[j]>=0 else ''])
    path.with_suffix('.json').write_text(json.dumps(info,indent=2)+'\n')
    print(f'{s.prefix.name} saved {len(s.t)} samples, {info["matched_unique_ids"]} matched, '
          f'{info["nonmonotone"]} order violations. {path.with_suffix(".json")}',flush=True)
    for item in info['windows']:
        print('{start}-{stop}  {unique_images} distinct, {unresolved} unresolved, '
              '{progress_fps:.3f} progress fps, {visible_fps:.3f} visible fps'.format(**item))
    if info['quality']:print(json.dumps(info['quality']),flush=True)
    return info
