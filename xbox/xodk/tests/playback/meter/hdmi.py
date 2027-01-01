# SPDX-License-Identifier: GPL-2.0-or-later
"""Match rolling HDMI video and audio windows independently to a known file. No synthetic marker."""
from pathlib import Path
import re,os,sys,math,subprocess,json,statistics
sys.path.insert(0,str(Path(__file__).with_name('pytools')))
import numpy as np
ff=os.environ.get('FFMPEG','ffmpeg')

def decode(p,start,length,vf):
    cmd=[ff,'-hide_banner','-nostdin','-loglevel','info','-nostats','-threads','3']
    if start:cmd+=['-ss',str(start)]
    cmd+=['-i',str(p),'-t',str(length),'-filter_threads','2','-threads','2']
    if vf:cmd+=['-an','-vf',vf+',showinfo=checksum=0','-pix_fmt','gray','-fps_mode','passthrough','-f','rawvideo']
    else:cmd+=['-vn','-af','aresample=8000,ashowinfo','-ac','1','-ar','8000','-f','f32le']
    res=subprocess.run(cmd+['-'],capture_output=True,check=True)
    pts=np.array([float(m[1]) for m in re.finditer(r'n:\s*\d+ pts:\s*-?\d+ pts_time:([-.0-9e+]+)',res.stderr.decode(errors='ignore'))])
    if not vf:
        # An audio capture can have a timestamp gap even though the raw
        # PCM bytes are contiguous. Rebuild time per decoded sample from
        # each resampled block. Keep the discontinuity visible.
        pcm=np.frombuffer(res.stdout,'<f4').astype(float)
        blocks=[(float(t),int(n)) for t,n in re.findall(
            r'pts_time:([-.0-9e+]+).*?rate:8000 nb_samples:(\d+)',res.stderr.decode(errors='ignore'))]
        if not blocks:raise ValueError('no audio timestamps')
        times=np.concatenate([t+np.arange(n)/8000 for t,n in blocks])
        if len(times)<len(pcm):raise ValueError('audio timestamp coverage')
        return pcm,times[:len(pcm)]+start
    w=64
    x=np.frombuffer(res.stdout,'u1').reshape(-1,w*36).astype(np.float32)
    if len(pts)<len(x):raise ValueError('no frame timestamps')
    return x,pts[:len(x)]+start

def audio(ref,capture,start):
    ref,rt=decode(ref,start,61,None)
    data,ct=decode(capture,0,28,None)
    n=8192
    fft=1<<int(math.ceil(math.log2(len(ref)+n)))
    ft=np.fft.rfft(ref,fft)
    rms=np.r_[0,np.cumsum(ref*ref)]
    denom=np.sqrt(np.maximum(rms[n:]-rms[:-n],1.e-15))
    rows=[]
    for lo in range(2000,len(data)-n,4000):
        if np.max(np.abs(np.diff(ct[lo:lo+n])-1/8000))>.015:continue
        y=data[lo:lo+n]
        if (y@y)/n<1e-8:continue
        scores=np.fft.irfft(np.conj(np.fft.rfft(y,fft))*ft,fft)[:len(denom)]/denom/np.linalg.norm(y)
        k=int(np.argmax(scores))
        if scores[k]>.35:
            center=ct[lo+n//2]
            rows.append((center,rt[k+n//2]-center,float(scores[k])))
    if not rows:raise ValueError('no audio correspondence')
    gaps=np.diff(ct)-1/8000
    return rows,[round(float(v)*1000,3) for v in gaps[np.abs(gaps)>.015]]

def compare(ref,capture,hint,fps,height):
    start=max(0,int(hint)-15)
    if height%2:raise ValueError('even height required')
    a,discontinuities=audio(ref,capture,start)
    def live(t):return min(a,key=lambda r:abs(t-r[0]))[1]
    filt='scale=64:36:flags=area,format=gray'
    video,vt=decode(ref,start,61,filt)
    screen,st=decode(capture,0,28,f'crop=1280:{height}:0:{(720-height)//2},'+filt)
    def normalize(x):
        x=x-x.mean(axis=1,keepdims=True)
        return x / np.maximum(x.std(axis=1,keepdims=True),1.)
    screen=normalize(screen)
    video=normalize(video)
    estimates=[]
    for t in np.arange(0.5,st[-1]-.5,.5):
        if min(abs(t-r[0]) for r in a)>.8:continue
        indices=np.where((t-.45<=st)&(st<t+.45))[0]
        if len(indices)<15:continue
        # Score constant-lag candidates at the actual capture sample times.
        # Average whole windows so a static or duplicated picture cannot dominate.
        offsets=np.arange(-300,301,4)/1000
        ref_time=live(t)+st[indices,None]+offsets[None,:]
        pos=np.clip(np.searchsorted(vt,ref_time,side='right')-1,0,len(vt)-1)
        error=np.array([((screen[indices]-video[k])**2).mean() for k in pos.T])
        m=int(error.argmin())
        competitor=min(error[np.abs(offsets-offsets[m])>.060])
        if error[m]<.40 and competitor>error[m]*1.07+0.00005:
            estimates.append([round(float(t),4),round(float(offsets[m]*1000)),round(float(error[m]),5)])
    if not estimates:raise ValueError('no distinctive video matches')
    audio_offsets=[v[1] for v in a]
    video_offsets=[v[1] for v in estimates]
    return dict(capture_audio_gaps_ms=discontinuities,audio_windows=len(a),first_audio_offset=round(a[0][1],4),last_audio_offset=round(a[-1][1],4),
                audio_drift_ms=round(1000*(max(audio_offsets)-min(audio_offsets)),1),
                min_correlation=round(min(v[2] for v in a),3),video_frames=len(screen),
                max_capture_gap_ms=round(1000*np.diff(st).max(),2),
                video_windows=len(estimates),median_video_lead_ms=statistics.median(video_offsets),
                p05_video_lead_ms=round(float(np.percentile(video_offsets,5))),
                p95_video_lead_ms=round(float(np.percentile(video_offsets,95))),
                video=estimates,audio=a)

if __name__=='__main__':
    ref,cap=map(Path,sys.argv[1:3])
    result=compare(ref,cap,*map(int,sys.argv[3:6]))
    cap.with_suffix('.av.json').write_text(json.dumps(result,indent=2))
    print({k:v for k,v in result.items() if k not in ('audio','video')})
