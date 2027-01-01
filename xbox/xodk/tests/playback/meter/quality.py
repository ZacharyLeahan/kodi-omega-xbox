# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline relative comparison to the Lanczos-scaled open film masters."""
from pathlib import Path
import os,sys,subprocess,csv,math,statistics,json
ff=Path(os.environ['FFMPEG']).resolve()
root=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2]).resolve()
out.mkdir(exist_ok=True)
peaks={x['filename']:float(x['peak_start_seconds']) for x in csv.DictReader((root/'bitrates.csv').open())}
def run(row):
    name=row['filename']
    key=name[0]+name[-5]
    src=root/'source'/dict(B='Bunny.mp4',S='00000.m2ts',T='Tears.mp4')[name[0]]
    h=int(name.split('1280x')[1][:3]);fps=int(row['fps'])
    output=out/(key+'.quality.json')
    raw=out/(key+'.json')
    if not output.exists():
        if raw.exists():raise RuntimeError(f'unexpected existing pass {raw}')
        crop='crop=1920:818:0:130,' if name[0]=='S' else ''
        norm=f'settb=1/{fps},setpts=N,setsar=1,format=yuv420p'
        graph=(f'[0:v:0]{norm}[encoded];[1:v:0]{crop}scale=1280:{h}:flags=lanczos,{norm}[ref];'
               f'[encoded][ref]libvmaf=log_fmt=json:log_path={key}.json:n_threads=3:n_subsample=4:feature=name=psnr|name=float_ssim:shortest=1')
        cmd=[ff,'-nostdin','-hide_banner','-nostats','-loglevel','error','-threads','2','-i',root/'xbox'/name,'-threads','2','-i',src,'-filter_complex_threads','2','-filter_complex',graph,'-an','-sn','-dn','-f','null','-']
        with (out/(key+'.log')).open('w') as log:
            subprocess.run(cmd,stdout=log,stderr=log,cwd=out,creationflags=getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0),check=True)
        info=json.loads(raw.read_text())
        frames=info['frames']
        assert [f['frameNum'] for f in frames]==list(range(0,int(row['frames']),4))
        values=[f['metrics']['vmaf'] for f in frames]
        psnr=[f['metrics']['psnr_y'] for f in frames]
        ssim=[f['metrics']['float_ssim'] for f in frames]
        peak=[v for v,f in zip(values,frames) if peaks[name]<=f['frameNum']/fps<peaks[name]+1]
        result=dict(key=key,samples=len(values),vmaf=round(statistics.mean(values),2),
                    vmaf_p05=round(sorted(values)[len(values)//20],2),
                    peak_window_vmaf=round(statistics.mean(peak),2),ssim=round(statistics.mean(ssim),5),
                    mean_psnr_y_db=round(statistics.mean(psnr),2),library=info.get('version',''))
        output.write_text(json.dumps(result))
    return json.loads(output.read_text())
rows=[]
for r in csv.DictReader((root/'verified.csv').open()):
    m=run(r)
    print(m,flush=True)
    rows.append(m)
with (out/'quality.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
