# SPDX-License-Identifier: LGPL-2.1-or-later
from pathlib import Path
import csv,os,subprocess as sp
here=Path(__file__).resolve().parent
out=Path(os.environ['MV_OUT']).resolve()
exe=out/('lines.exe' if os.name=='nt' else 'lines')
sp.run(['gcc','-O3','-std=c17',here/'lines.c','-o',exe],check=True)
cols='window width height calls ok coded zero half large wide straddles fragments rows stockhints'.split()
cols += [p+k for p in ('raster','chen','tile') for k in ('Cold','1','4','8')]
cols += 'left right both alt y yright stock fresh fresh_hints smart smart_hints allmb allmb_hints'.split()
with (out/'lines.csv').open('w',newline='') as f:
    writer=csv.writer(f)
    writer.writerow(cols)
    for rec in sorted(out.glob('*.rec')):
        row=sp.check_output([exe,rec.stem,rec],text=True).strip().split(',')
        assert len(row)==len(cols)
        writer.writerow(row)
def pc(a,b):
    return round(100*a/b,1)
def ratio(a,b):
    return round(a/b,2)
rows=[]
for r in csv.DictReader((out/'lines.csv').read_text().splitlines()):
    name=r.pop('window')
    g={k:int(v) for k,v in r.items()}
    calls,ok,miss=g['calls'],g['ok'],g['raster8']
    z={'window':name,'calls':calls,'visible':pc(ok,calls),'coded':pc(g['coded'],ok),'still':pc(g['zero'],ok),'hpel':pc(g['half'],ok),'large':pc(g['large'],ok),'split':pc(g['wide'],ok)}
    for key in ('rasterCold','chenCold','tileCold','raster8','chen8','tile8','rows','fragments','fresh_hints','smart_hints','allmb_hints'):
        z[key]=ratio(g[key],ok)
    for key in ('stock','left','right','both','alt','yright','fresh','smart','allmb'):
        z[key]=pc(g[key],miss)
    rows.append(z)
with (out/'layout.csv').open('w',newline='')as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]))
    w.writeheader();w.writerows(rows)
print((out/'layout.csv').read_text())
