# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare the adaptive file against the same scaled reference and count inter symbols."""
import argparse,csv,json,statistics,os,subprocess
from pathlib import Path

def index(root, name):
    x=json.loads((root/(name+'.json')).read_text())
    f=x['frames']
    if [i['frameNum'] for i in f]!=list(range(0,19037,4)):
        raise ValueError('unexpected VMAF frame grid')
    return x['version'],f

def quality(ff,film,src,folder):
    norm='settb=1/30,setpts=N,setsar=1,format=yuv420p'
    graph=(f'[0:v:0]{norm}[encoded];[1:v:0]scale=1280:720:flags=lanczos,{norm}[ref];'
           '[encoded][ref]libvmaf=log_fmt=json:log_path=zones-quality.json:n_threads=3:n_subsample=4:feature=name=psnr|name=float_ssim:shortest=1')
    subprocess.run([ff,'-loglevel','error','-nostdin','-threads','2','-i',film,'-threads','2','-i',src,
                    '-filter_complex_threads','2','-filter_complex',graph,'-an','-sn','-dn','-f','null','-'],
                   cwd=folder,creationflags=getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0),check=True)

def load_count(path):
    data=[]
    with path.open(newline='') as f:
        for i,row in enumerate(csv.reader(f)):
            if abs(int(row[0])-i*1e6/30)>1 or int(row[1]) not in (1,2):
                raise ValueError('only I/P 30 fps supported')
            data.append((int(row[12]),int(row[13]),int(row[2])-int(row[5])+int(row[3])))
    if len(data)!=19037:
        raise ValueError('incomplete texture census')
    return data

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('masters',type=Path,help='source folder with original Bunny.mp4')
    p.add_argument('movie',type=Path,help='completed zones.py folder')
    p.add_argument('quality',type=Path,help='meter/quality.py output')
    p.add_argument('workload',type=Path,help='vlc/workload.py output')
    p.add_argument('out',type=Path)
    p.add_argument('--ffmpeg',default=os.environ.get('FFMPEG','ffmpeg'))
    a=p.parse_args()
    z=json.loads((a.movie/'zones.json').read_text())
    if z['frames']!=19037 or z['mismatches']:
        raise ValueError('complete the frame check first')
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    quality(a.ffmpeg,(a.movie/'B-zone.mp4').resolve(),(a.masters/'Bunny.mp4').resolve(),out)
    counts={}
    scores={}
    versions=set()
    for q in (3,4,5):
        counts[q]=load_count(a.workload/f'Big-Buck-Bunny-1280x720-30-Q{q}.texture.csv')
        version,scores[q]=index(a.quality,'B'+str(q))
        versions.add(version)
    version,scores['zones']=index(out,'zones-quality')
    versions.add(version)
    if len(versions)!=1:
        raise ValueError('VMAF versions differ')
    counts['zones']=[counts[next((q for a,b,q in z['zones'] if a*30<=i<b*30),3)][i] for i in range(19037)]
    with (out/'cost.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('variant first_picture end_exclusive inter intra coded_blocks samples vmaf mean_ssim mean_y_db library'.split())
        for a,b in [(0,19037),(66*30,84*30),(424*30,440*30),(543*30,565*30),(586*30,604*30)]:
            for key,data in counts.items():
                windows=[x['metrics'] for x in scores[key] if a<=x['frameNum']<b]
                means=[round(statistics.mean(x[col] for x in windows),6) for col in ('vmaf','float_ssim','psnr_y')]
                w.writerow([key,a,b,*map(sum,zip(*data[a:b])),len(windows),*means,version])

if __name__=='__main__':
    main()
