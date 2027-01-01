# SPDX-License-Identifier: GPL-2.0-or-later
"""Look for deep mutes against verified full-film HDMI sound matches.
No waveform output. The positive control operates on in-memory samples only.
"""
import argparse
import csv
from pathlib import Path
import numpy as np
from clockmatch import FS, decode, sha, write

SOURCE='50059822588ea4d44d867676d9e1d976f9471f76954a8c926a6d6f811dd11beb'
Q5='c46b2964e4aa3bb5121ec1db4d41d71f69fff7c674be06077eae40afa52e9b09'
Q5_TAIL='da39be070754617d896d2be810afd64c60a4242b882a943407561b958145312a'
HOP=FS*4//1000
SIZE=FS*16//1000
STEP=FS//1000

def energy(pcm):
    return np.r_[0., np.cumsum(pcm*pcm, dtype=np.float64)]

def power(s, i):
    return np.maximum((s[i+SIZE]-s[i])/SIZE,1.e-16)

def assess(reference,captured,centers,locations):
    # Take the quietest reference patch in a two millisecond neighborhood.
    # A genuine sharp transition should not by itself count as an output loss.
    s=energy(reference)
    low=np.minimum.reduce([power(s, locations+j*STEP) for j in range(-2,3)])
    active=low>=1.e-4  # -40 dBFS RMS or louder throughout the neighborhood
    if np.count_nonzero(active)<1000:
        raise ValueError('too little comparable sound')
    wanted=power(s, locations[active])
    orig=power(energy(captured), centers[active])
    gain=float(np.median(10*np.log10(orig/wanted)))
    if not -30<gain<12:
        raise ValueError('unexpected path gain')
    def screen(received):
        p=10*np.log10(received/low[active])-gain
        return p,centers[active][p < -24.]
    level,fail=screen(orig)
    # A single 1,024-sample mixer period at 48 kHz lasts 21.33 ms.
    # Check sensitivity in an originally well aligned, active interval.
    choices=centers[active][(level > -2)&(level < 2)]
    at=choices[len(choices)//2]
    probe=captured.copy()
    probe[at:at+round(1024*FS/48000)]=0.
    _,detected=screen(power(energy(probe),centers[active]))
    if at not in detected:
        raise ValueError('positive control missed')
    return dict(compared=int(active.sum()),quiet=int((~active).sum()),
                gain_db=round(gain,3),minimum_db=round(float(min(level)),3),
                deep_mutes=len(fail),first_capture_sample=int(fail[0]) if len(fail) else '',
                injection_detected=1)

def analyze(ref,rt,folder,clip,*,q5_tail=False):
    with (folder/'clocks.csv').open() as f:
        row,=[v for v in csv.DictReader(f) if v['capture']==clip.stem]
    if row['sha256']!=sha(clip):
        raise ValueError('wrong capture')
    with (folder/(clip.stem+'.csv')).open() as f:
        windows=[v for v in csv.DictReader(f) if v['reason']=='matched']
    t=np.array([float(r['t']) for r in windows])
    o=np.array([float(r['audio_offset_ms'])/1000 for r in windows])
    if q5_tail:
        # Require every match in this one digest-pinned tail. Preserve the
        # full-film threshold for all other calls and the active-audio gate.
        if (row['sha256']!=Q5_TAIL or row['windows']!='202' or len(t)!=202
                or t[-1]-t[0]<100 or max(np.diff(t))>.51
                or float(row['first_source_s'])!=533.6 or float(row['last_source_s'])!=634.1):
            raise ValueError('wrong Q5 tail or incomplete coverage')
    if len(t)!=int(row['matched']) or (not q5_tail and len(t)<1000) or min(np.diff(t))<=0:
        raise ValueError('incomplete clock matching')
    pcm,ct=decode(clip,0,700,None)
    ii=np.arange(0,len(pcm)-SIZE,HOP)
    mid=ct[ii+SIZE//2]
    idx=np.searchsorted(t,mid).clip(1,len(t)-1)
    eligible=(mid>=t[0])&(mid<=t[-1])&(np.diff(t)[idx-1]<=1.01)&(np.abs(np.diff(o)[idx-1])<=.003)
    eligible &= np.abs(ct[ii+SIZE]-ct[ii]-SIZE/FS)<.002
    pos=np.searchsorted(rt,mid+np.interp(mid,t,o))-SIZE//2
    selected=eligible&(pos>=2*STEP)&(pos+SIZE+2*STEP<=len(rt))
    result=assess(ref,pcm,ii[selected],pos[selected])
    return dict(label=clip.stem,sha256=row['sha256'],windows=len(ii),outside_or_uncertain=int((~selected).sum()),**result)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('source',type=Path)
    p.add_argument('clocks',type=Path)
    p.add_argument('clip',type=Path,nargs='+')
    p.add_argument('--out',type=Path,required=True)
    variants=p.add_mutually_exclusive_group()
    variants.add_argument('--q5-full',action='store_true',help='The complete Q5 donor with the full-film matching threshold')
    variants.add_argument('--q5-tail',action='store_true',help='Only the paired clean Q5 tail with all 202 matches')
    a=p.parse_args()
    if sha(a.source)!=(Q5 if a.q5_tail or a.q5_full else SOURCE):
        raise ValueError('wrong reference')
    raw,rt=decode(a.source,0,636,None)
    results=[analyze(raw,rt,a.clocks,path,q5_tail=a.q5_tail) for path in a.clip]
    write(a.out,results)
    for r in results:
        print(r)
