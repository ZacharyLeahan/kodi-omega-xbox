# SPDX-License-Identifier: LGPL-2.1-or-later
"""Check the signed VLC kit's three movie SHA-256 values and test summary."""
from pathlib import Path
import hashlib,csv,os,sys
here=Path(__file__).parent.resolve()
def inputs():
    movies=Path(os.environ['MV_MOVIES']).resolve(strict=True)
    vlc=Path(os.environ['MV_VLC']).resolve(strict=True)
    files={}
    for row in csv.DictReader((vlc/'inputs.csv').read_text().splitlines()):
        if not row['filename'].endswith('Q3.mp4'):continue
        movie=movies/row['filename']
        if movie.stat().st_size!=int(row['bytes']):raise ValueError('File size mismatch '+movie.name)
        h=hashlib.sha256()
        with movie.open('rb') as f:
            while chunk:=f.read(1<<20):h.update(chunk)
        if h.hexdigest()!=row['sha256']:raise ValueError('Movie digest mismatch '+movie.name)
        if [movie]!=list(movies.glob(movie.name[0]+'*Q3.mp4')):raise ValueError('Ambiguous movie '+movie.name)
        print('MATCH',movie.name,h.hexdigest(),flush=True)
        files[movie.name]=h.hexdigest()
    if len(files)!=3:raise ValueError('Expected three Q3 MP4 files')
def summary():
    out=Path(os.environ['MV_OUT']).resolve(strict=True)
    for name in 'lines layout audit-smart audit-wave audit-allmb matches'.split():
        f=name+'.csv'
        if (out/f).read_text()!=(here/f).read_text():raise ValueError('Different results '+f)
        print('MATCH',f)
if __name__=='__main__':
    inputs()
    if '--summary' in sys.argv:summary()
