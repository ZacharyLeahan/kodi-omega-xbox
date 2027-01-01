# SPDX-License-Identifier: LGPL-2.1-or-later
"""Compare completed full-film logs with a control, preserving both identities."""
from pathlib import Path
import argparse,csv,sys,hashlib,re
def full(folder,variant):
    inputs={r['filename']:r for r in csv.DictReader((Path(__file__).parent/'inputs.csv').read_text().splitlines())}
    files=[]
    for p in sorted((folder/'ref').glob('*.log')):
        stem=p.stem.removesuffix('-0-10000000')
        if stem==p.stem and not re.search(r'-Q[345]$',stem):
            continue
        rate=30 if '-30-' in stem else 24 if '-24-' in stem else None
        if rate is None:raise RuntimeError('Supply the named Blender 24/30 fps test encodes')
        alt=folder/variant/p.name
        if not alt.is_file():continue
        ref=p.read_bytes()
        table=p.with_suffix('.csv').read_bytes()
        if alt.read_bytes()!=ref or alt.with_suffix('.csv').read_bytes()!=table:
            raise ValueError('Mismatched decoded output '+stem)
        fields=dict(re.findall(r'(\w+)=(\S+)',ref.decode().strip().splitlines()[-1]))
        frames=int(fields['frames'])
        stamps=[int(line.split(b',',1)[0]) for line in table.splitlines()]
        if len(stamps)!=frames or any(abs(i*1e6-s*rate)>rate for i,s in enumerate(stamps)):
            raise ValueError('Noncontinuous timestamps '+stem)
        if int(fields['decoded'])!=frames:raise ValueError('Partial decode '+stem)
        movie=stem+'.mp4'
        if movie not in inputs or frames!=int(inputs[movie]['frames']) or rate!=int(inputs[movie]['fps']):
            raise ValueError('Unexpected frame count or input name '+stem)
        files.append(dict(movie=movie,rate=rate,frames=frames,dimensions=fields['dims'],
                          profile=fields['profile'],yuv_sha256=fields['sha'],
                          timestamp_picture_adler_sha256=hashlib.sha256(table.replace(b'\r\n',b'\n')).hexdigest()))
    return files
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('out',type=Path)
    p.add_argument('--variant',default='vlc')
    p.add_argument('--partial',action='store_true')
    p.add_argument('--film-dir',type=Path,help='Verify source files against inputs.csv')
    args=p.parse_args()
    if args.film_dir:
        for record in csv.DictReader((Path(__file__).parent/'inputs.csv').read_text().splitlines()):
            digest=hashlib.sha256()
            with (args.film_dir/record['filename']).open('rb') as stream:
                while chunk:=stream.read(1048576):digest.update(chunk)
            if digest.hexdigest()!=record['sha256']:raise ValueError('Mismatched source '+record['filename'])
    rows=full(args.out,args.variant)
    if not rows or (len(rows)!=9 and not args.partial):raise ValueError(f'{len(rows)} complete matches, expected 9')
    w=csv.DictWriter(sys.stdout,list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    print(len(rows),'matched movies,',sum(row['frames'] for row in rows),'frames',file=sys.stderr)
