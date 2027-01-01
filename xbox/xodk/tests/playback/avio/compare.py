# SPDX-License-Identifier: LGPL-2.1-or-later
"""Compare MP4 packet data and positions before/after the seek.o experiment."""
import argparse,csv,re,subprocess,sys
from pathlib import Path

def compare(folder,movie,seek_ms,cap):
    rows=[]
    for name in ['legacy','bounded']:
        p=subprocess.run([folder/(name+'.exe'),movie,str(cap),str(seek_ms)],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
        data=dict(re.findall(r'(\w+)=(\S+)',p.stderr.splitlines()[-1]))
        assert 'sha' in data
        reads=list(csv.DictReader(p.stdout.splitlines()))
        direct=sum(int(r['delivered']) for r in reads if int(r['requested'])>int(data['buffer']))
        row=dict(movie=movie.name,seek_ms=seek_ms,cap=cap,build=name,direct_bytes=direct,**data)
        rows.append(row)
    keys=['packets','videos','sha']
    assert all(rows[0][k]==rows[1][k] for k in keys),rows
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('movies',type=Path,nargs='+')
    p.add_argument('--seek-ms',type=int,default=0)
    p.add_argument('--cap',type=int,default=0)
    args=p.parse_args()
    out=None
    for movie in args.movies:
        for row in compare(args.folder.resolve(),movie,args.seek_ms,args.cap):
            if out is None:
                out=csv.DictWriter(sys.stdout,list(row),lineterminator='\n')
                out.writeheader()
            out.writerow(row)
        sys.stdout.flush()
