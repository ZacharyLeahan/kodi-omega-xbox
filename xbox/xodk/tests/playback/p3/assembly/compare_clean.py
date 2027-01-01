# SPDX-License-Identifier: GPL-2.0-or-later
"""One offline pass over completed p3-bench clean25v* and clean24v* saved recordings."""
import argparse, contextlib, csv, io, json, re, struct, sys
from pathlib import Path

sys.dont_write_bytecode=True
from audit import HERE, Sample, WINDOWS, audit, fusion, media, np, prefix, probe, span

SCENES={25:[('opening',0,548),('opening_120',120,548),('hard',648,1216)],
        24:[('opening',72,213),('hard',285,378)]}
COLUMNS=('clip source_fps scene first_id last_id status first_sample last_sample elapsed_s '
         'expected identified missing ambiguous_onsets conflicting_ids progress_fps visible_fps '
         'reference_fps quality_pairs pairs_requested Y_ssim8 U_ssim8 V_ssim8 '
         'matched_quality_ids unresolved_ranges pts_gaps sha256').split()

def finalized(path):
    # A recording in progress can have a filename well before it has a movie atom.
    if path.suffix.lower()!='.mp4':return False
    end=path.stat().st_size
    seen=set()
    with path.open('rb') as f:
        while f.tell()<end:
            pos=f.tell()
            size,kind=struct.unpack('>I4s',f.read(8))
            if size==1:size=struct.unpack('>Q',f.read(8))[0]
            if size==0:size=end-pos
            if size<8 or pos+size>end:return False
            seen.add(kind)
            f.seek(pos+size)
    return {b'moov',b'mdat'}<=seen

def write(out,name,columns,rows):
    with (out/name).open('w',newline='') as f:
        wr=csv.DictWriter(f,columns,lineterminator='\n')
        wr.writeheader()
        wr.writerows(rows)

def rows(info,reference,targets,out):
    fps=info['source_fps']
    metrics={}
    if info['quality']:
        with (out/(info['label']+'.quality.csv')).open(newline='') as f:
            metrics={int(q['source_id']):q for q in csv.DictReader(f)}
    for scene,i,j in SCENES[fps]:
        w=next((v for v in info['windows'] if (v['start'],v['stop'])==(i,j)),None)
        ref=span(reference,reference.id,reference.id>=0,i,j)
        if not ref or ref['unresolved']:raise ValueError('Incomplete reference window')
        row=dict(clip=info['label'],source_fps=fps,scene=scene,first_id=i,last_id=j,
                 reference_fps=ref['visible_fps'],expected=j-i+1,sha256=info['sha256'],
                 pts_gaps=info['saved_pts_gaps'],status='unresolved endpoints or order')
        if w:
            conflicts=sum(i<=a<=j or i<=b<=j for a,b in info.get('differing_ids_image_vs_trace',[]))
            ambiguous=w['candidate_onsets']-w['unique_images']
            reasons=[label for val,label in [(w['unresolved'],'missing IDs'),(ambiguous,'ambiguous onsets'),
                (conflicts,'conflicting trace IDs'),(info['saved_pts_gaps'],'PTS gaps')] if val]
            row.update(status=', '.join(reasons) or 'verified',first_sample=w['first_cam'],
                last_sample=w['last_cam'],elapsed_s=w['duration_s'],identified=w['unique_images'],
                missing=w['unresolved'],ambiguous_onsets=ambiguous,conflicting_ids=conflicts,
                progress_fps=w['progress_fps'],visible_fps=w['visible_fps'],
                unresolved_ranges=json.dumps(w['missing_ranges'],separators=(',',':')))
        sel=[int(k) for k in targets[scene] if k in metrics]
        row.update(quality_pairs=len(sel),pairs_requested=len(targets[scene]),
                   matched_quality_ids=' '.join(map(str,sel)))
        for p in ('Y_ssim8','U_ssim8','V_ssim8'):
            if sel:row[p]=round(float(np.mean([float(metrics[k][p]) for k in sel])),6)
        yield row

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--input',type=Path,required=True)
    ap.add_argument('--pairs',type=int,default=16,help='fixed SSIM samples per window, 0 to skip')
    ap.add_argument('--reference',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    if not 0<=args.pairs<=32:ap.error('--pairs must be in 0..32')
    if not args.input.is_dir():ap.error('Missing input directory')
    out=args.output
    fusion.w=out/'cache'
    out.mkdir(exist_ok=True,parents=True)
    fusion.w.mkdir(exist_ok=True)
    refs={}
    verified,inconclusive,skipped=[],[],[]
    for marker in sorted(args.input.glob('clean2?v*-capture.txt')):
        match=re.fullmatch(r'clean(24|25)v.+-capture\.txt',marker.name)
        if not match:continue
        fps=int(match[1])
        try:
            if not marker.read_text(encoding='utf-8-sig').strip():raise ValueError('Empty marker')
            source=prefix(marker)
            if not finalized(media(source)):raise ValueError('Unfinalized MP4')
            sample=Sample(source,fps)
            if sample.t[-1] < {25:65.5,24:41.5}[fps]:raise ValueError('Short recording')
            if fps not in refs:
                ref=Sample(args.reference/f'bankFusion{fps}',fps)
                if ref.trace is None:raise ValueError('Missing reference trace')
                (out/f'bankFusion{fps}.json').write_text(json.dumps(probe(ref),indent=2)+'\n')
                refs[fps]=ref
                WINDOWS[fps]=[(i,j) for _,i,j in SCENES[fps]]
            targets={label:np.rint(np.linspace(i,j,args.pairs)).astype(int)
                     for label,i,j in SCENES[fps]}
            indices=np.unique(np.concatenate(list(targets.values())))
            with contextlib.redirect_stdout(io.StringIO()):
                info=audit(sample,refs[fps],len(indices),out,indices)
            for row in list(rows(info,refs[fps],targets,out)):
                (verified if row['status']=='verified' else inconclusive).append(row)
                print(row['clip'],row['scene'],row['status'],row.get('visible_fps',''),flush=True)
        except Exception as e:
            skipped.append(dict(marker=marker.name,reason=f'{type(e).__name__} {e}'))
            print('Skip',marker.name,skipped[-1]['reason'],flush=True)
    write(out,'summary.csv',COLUMNS,verified)
    write(out,'inconclusive.csv',COLUMNS,inconclusive)
    write(out,'skipped.csv',['marker','reason'],skipped)
    print(out,len(verified),'verified,',len(inconclusive),'inconclusive,',len(skipped),'skipped')
    return 0 if verified or inconclusive else 1

if __name__=='__main__':sys.exit(main())
