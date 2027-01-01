# SPDX-License-Identifier: GPL-2.0-or-later
"""Independent Cam Link check of the existing Big Buck Bunny donor frame label.
No expected starting frame or cadence needed. Do not infer lost labels.
"""
import argparse, hashlib, csv, json, math, os, sys, subprocess
from pathlib import Path
from collections import Counter
import numpy as np

FIRST=328
N_FRAMES=19037
H,W=13,312
class Reader:
    def __init__(self,path,ffmpeg):
        self.path=path
        self.ffmpeg=ffmpeg

    def read(self):
        # Label in the supplied master, displayed at the same 1280x720 geometry.
        command=[self.ffmpeg,'-nostdin','-v','error','-xerror','-threads','3','-i',self.path,
                 '-filter_threads','1','-map','0:v:0','-vf',
                 'crop=624:26:328:434,scale=312:13:flags=area,format=gray',
                 '-fps_mode','passthrough','-f','rawvideo','-']
        with subprocess.Popen(command,stdout=subprocess.PIPE,stdin=subprocess.DEVNULL) as p:
            while True:
                x=p.stdout.read(240*W*H)
                if not x:
                    break
                yield np.frombuffer(x,dtype=np.uint8).reshape(-1,H,W)
            if p.wait():
                raise RuntimeError('ffmpeg refused capture')

def region(length,index):
    # x positions in the scaled donor. Region -1 checks the fixed Frame prefix,
    # 0..length-1 independently classify each digit without time context.
    x=508-(length-1)*11.1
    if index<0:
        return slice(round((x-FIRST-124)/2),round((x-FIRST-9)/2))
    return slice(round((x-FIRST+index*22.2)/2),round((x-FIRST+(index+1)*22.2)/2))

def norm(data):
    x=np.clip((data.astype(np.float32)-90)/96,0,1)
    x=x.reshape(len(x),-1)
    return x/np.maximum(.001,np.linalg.norm(x,axis=1,keepdims=True))

def train(frames):
    if len(frames)!=N_FRAMES:raise ValueError('expected 19037 source pictures')
    result={}
    for size in range(1,6):
        indices=np.arange(0 if size==1 else 10**(size-1),min(N_FRAMES,10**size))
        for pos in range(-1,size):
            mat=norm(frames[indices,:,region(size,pos)])
            symbols=np.zeros(len(indices),np.int32) if pos<0 else (indices//(10**(size-1-pos)))%10
            pool=np.zeros((1 if pos<0 else 10,mat.shape[1]),np.float32)
            for i in np.unique(symbols):
                row=mat[symbols==i].mean(axis=0)
                pool[i]=row/max(.001,np.linalg.norm(row))
            result[f's{size}d{pos+1}']=pool
    return result

def decode(frames,model):
    prefix=[]
    for size in range(1,6):
        x=norm(frames[:,:,region(size,-1)])
        prefix.append((x@model[f's{size}d0'].T).ravel())
    prefix=np.stack(prefix,axis=1)
    layout=np.argmax(prefix,axis=1)+1
    sorted_prefix=np.sort(prefix,axis=1)
    score=sorted_prefix[:,-1].copy()
    gap=score-sorted_prefix[:,-2]
    labels=np.zeros(len(frames),dtype=np.int32)
    for size in range(1,6):
        keep=np.where(layout==size)[0]
        if not len(keep):continue
        for pos in range(size):
            values=norm(frames[keep,:,region(size,pos)])@model[f's{size}d{pos+1}'].T
            order=np.sort(values,axis=1)
            labels[keep]=labels[keep]*10+np.argmax(values,axis=1)
            score[keep]=np.minimum(score[keep],order[:,-1])
            gap[keep]=np.minimum(gap[keep],order[:,-1]-order[:,-2])
    ok=(score>=.70)&(gap>.020)&(labels<N_FRAMES)
    for size in range(2,6):
        ok[(layout==size)&(labels<10**(size-1))]=False
    return labels,score,gap,ok

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('model',type=Path)
    p.add_argument('videos',type=Path,nargs='*')
    p.add_argument('--source',type=Path)
    p.add_argument('--ffmpeg',default=os.environ.get('FFMPEG','ffmpeg'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    if a.source:
        if a.model.exists():raise ValueError('refuse to replace model')
        ref=np.concatenate(list(Reader(a.source,a.ffmpeg).read()))
        model=train(ref)
        labels,s,g,ok=decode(ref,model)
        wrong=np.where((labels!=np.arange(len(ref)))|~ok)[0]
        print('source',digest(a.source),'min similarity',s.min(),'min margin',g.min(),
              'failed',len(wrong),wrong[:12],flush=True)
        if len(wrong):
            for k in wrong[:8]:print(k,labels[k],s[k],g[k])
            raise ValueError('source label check')
        if decode(np.zeros((1,H,W)),model)[3].any():
            raise ValueError('blank frame accepted')
        np.savez(a.model,**model)
    else:
        model=dict(np.load(a.model,allow_pickle=False))
    for path in a.videos:
        if not path.is_file():raise ValueError(path)
        name=path.stem
        z=[decode(batch,model) for batch in Reader(path,a.ffmpeg).read()]
        labels,s,g,ok=[np.concatenate(x) for x in zip(*z)]
        accepted=np.flatnonzero(ok)
        if not len(accepted):raise ValueError('no source labels')
        seq=labels[ok]
        edges=np.flatnonzero(np.r_[True,np.diff(seq)!=0])
        ids=seq[edges]
        present=accepted[edges]
        # First/last labels may be cut by capture. Check onset intervals.
        holds=np.diff(present)
        diffs=np.diff(ids)
        histogram=dict(sorted(Counter(map(int,holds)).items()))
        result=dict(label=name,digest=digest(path),saved_samples=len(labels),accepted=len(accepted),
            first_sample=int(accepted[0]),last_sample=int(accepted[-1]),
            rejected_inside=int(accepted[-1]-accepted[0]+1-len(accepted)),
            first=int(ids[0]),last=int(ids[-1]),unique=len(np.unique(ids)),runs=len(ids),
            missing=int(np.maximum(0,diffs-1).sum()),backward=int((diffs<0).sum()),
            unconfirmed=int((~ok).sum()),min_similarity=round(float(s[ok].min()),5),
            min_margin=round(float(g[ok].min()),5),holds=histogram)
        print(result,flush=True)
        with (a.out/(name+'.csv')).open('x',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(('sample','read','similarity','margin','accepted'))
            w.writerows((i,int(k),round(float(a),5),round(float(b),5),int(c)) for i,(k,a,b,c) in enumerate(zip(labels,s,g,ok)))
        (a.out/(name+'.json')).write_text(json.dumps(result,indent=2)+'\n')

if __name__=='__main__':main()
