# SPDX-License-Identifier: GPL-2.0-or-later
"""Build and verify a separate scene-weighted Big Buck Bunny control. No encoding."""
import argparse, csv, hashlib, json, os, subprocess, sys
from pathlib import Path
from contextlib import ExitStack
import av

ZONES=((420,452,4),(539,570,5),(582,608,5))
FRAMES=19037

def require(ok,why):
    if not ok:
        raise ValueError(why)

def variant(i):
    return next((q for a,b,q in ZONES if a*30<=i<b*30),3)

def filehash(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def stream_id(media):
    require(len(media.streams)==2 and len(media.streams.video)==len(media.streams.audio)==1,'extra streams')
    v,a=media.streams.video[0],media.streams.audio[0]
    require((v.index,a.index)==(0,1),'track order')
    c=v.codec_context
    require(c.name=='mpeg4' and not c.has_b_frames and v.profile=='Simple Profile','requires Simple Profile, no B frames')
    require((c.width,c.height,v.average_rate,v.frames)==(1280,720,30,FRAMES),'video format')
    require((a.codec_context.name,a.codec_context.sample_rate,a.codec_context.channels)==('aac',48000,2),'audio format')
    return [(s.time_base,s.start_time,s.duration,s.frames,s.codec_context.extradata) for s in (v,a)]

def stamp(p):
    return (p.pts,p.dts,p.duration,p.time_base,tuple((t.data_type,bytes(t)) for t in p.iter_sidedata()))

def identity(p):
    return stamp(p),p.is_keyframe,p.size,hashlib.sha256(bytes(p)).digest()

def assemble(paths,out):
    dst=out/'B-zone.mp4'
    require(not dst.exists(),'refuse replacement')
    seen=[[],[]]
    with ExitStack() as ctx:
        inputs=[ctx.enter_context(av.open(path)) for path in paths]
        src=inputs[0]
        fmt=stream_id(src)
        require(all(stream_id(f)==fmt for f in inputs[1:]),'different stream geometry or initialization')
        extra=[(p for p in f.demux(video=0) if p.size) for f in inputs[1:]]
        last=None
        with av.open(dst,'w',format='mp4',options={'movflags':'+faststart','movie_timescale':'48000'}) as output:
            streams=[output.add_stream_from_template(s) for s in src.streams]
            for p in src.demux():
                if not p.size:
                    continue
                k=p.stream.index
                if k==0:
                    i=len(seen[0])
                    group=[p,*(next(v) for v in extra)]
                    require(all(stamp(x)==stamp(p) for x in group) and p.pts==p.dts and p.pts*p.time_base*30==i,'video timing')
                    q=variant(i)
                    if q!=last:
                        require(all(x.is_keyframe for x in group),f'non-common keyframe {i}')
                    last=q
                    p=group[q-3]
                seen[k].append(identity(p))
                # The demuxer infers end padding from the shortened final
                # MP4 sample. Mux that duration once, without adding the
                # inferred skip_samples side data a second time.
                if k==1 and len(seen[k])==29747:
                    require(p.duration==320,'unexpected AAC tail')
                    last_audio=av.Packet(bytes(p))
                    last_audio.time_base=p.time_base
                    last_audio.pts,last_audio.dts,last_audio.duration=p.pts,p.dts,p.duration
                    p=last_audio
                p.stream=streams[k]
                output.mux(p)
        require(all(next(x,None) is None for x in extra),'extra video packets')
    with av.open(dst) as check:
        require(stream_id(check)==fmt,'output timing or extradata changed')
        indices=[0,0]
        for p in check.demux():
            if not p.size:
                continue
            k=p.stream.index
            i=indices[k]
            require(identity(p)==seen[k][i],f'track {k}, packet {i} differs')
            indices[k]+=1
        require(indices==[FRAMES,29747],'packet count')
        require(indices==list(map(len,seen)),'truncated file')
    return dst,indices

def frames(ff,path):
    # One digest per fully decoded visible 4:2:0 frame, independent from packet checks.
    p=subprocess.run([ff,'-v','error','-nostdin','-xerror','-threads','2','-i',path,
                      '-map','0:v:0','-fps_mode','passthrough','-pix_fmt','yuv420p',
                      '-f','framehash','-hash','sha256','-'],stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE,text=True,check=True)
    digests=[]
    for line in p.stdout.splitlines():
        if not line or line[0]=='#':
            continue
        tid,dts,pts,duration,size,value=map(str.strip,line.split(','))
        require(int(pts)==len(digests) and int(size)==1382400 and len(value)==64,'unexpected frame')
        digests.append(value)
    require(len(digests)==FRAMES,'frame count')
    return digests

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('inputs',type=Path,help='folder with the three original encodes')
    a.add_argument('out',type=Path,help='new directory outside the movie originals')
    a.add_argument('--manifest',type=Path,default=Path(__file__).resolve().parent.parent/'vlc/inputs.csv')
    a.add_argument('--ffmpeg',default=os.environ.get('FFMPEG','ffmpeg'))
    args=a.parse_args()
    with args.manifest.open(encoding='utf-8-sig') as fp:
        records={row['filename']:row['sha256'] for row in csv.DictReader(fp)}
    inputs=[args.inputs/f'Big-Buck-Bunny-1280x720-30-Q{q}.mp4' for q in (3,4,5)]
    for path in inputs:
        require(filehash(path)==records[path.name],'input fingerprint mismatch')
    require(not args.out.resolve().is_relative_to(args.inputs.resolve()),'use a separate output directory')
    args.out.mkdir(parents=True,exist_ok=False)
    path,counts=assemble(inputs,args.out)
    print('Preserved packets',counts,path.name,path.stat().st_size,flush=True)
    expected=['']*FRAMES
    for q,p in enumerate(inputs,3):
        for i,digest in enumerate(frames(args.ffmpeg,p)):
            if variant(i)==q:
                expected[i]=digest
        print('Decoded reference',q,flush=True)
    actual=frames(args.ffmpeg,path)
    bad=[i for i,x in enumerate(actual) if x!=expected[i]]
    require(not bad,f'wrong reconstructed pictures {bad[:5]}')
    proof=dict(zones=ZONES,packet_counts=counts,frames=len(actual),mismatches=len(bad),
               video_sha256=hashlib.sha256(b''.join(bytes.fromhex(x) for x in actual)).hexdigest(),
               bytes=path.stat().st_size,sha256=filehash(path),av=av.__version__,
               by_q=[sum(variant(i)==q for i in range(FRAMES)) for q in [3,4,5]])
    (args.out/'zones.json').write_text(json.dumps(proof,indent=2)+'\n')
    print(proof)

if __name__=='__main__':
    main()
