# SPDX-License-Identifier: LGPL-2.1-or-later
"""Fixed source scenes complement the per-film sliding maxima from workload.py."""
from pathlib import Path
import argparse,csv,sys

windows={
    'Big': [('forest',35,40),('butterfly',79,84),('flying leaves',424,429),
            ('squirrel',433,438),('credits A',543,562),('credits B',586,605)],
    'Sintel': [('dragon',198,203),('canyon',384,389),('rock face',711,716),('credits',829,848)],
    'Tears': [('projection',216,221),('robot chase',468,473),('credits',593,612)]
}

def scene_rows(path,rate,frames):
    seq=[list(map(int,row)) for row in csv.reader(path.open())]
    if len(seq)!=frames or any(abs(i*1e6-row[0]*rate)>rate for i,row in enumerate(seq)):
        raise ValueError('Expected complete ordered frame records')
    film=path.name.split('-')[0]
    for label,start,end in windows[film]:
        part=seq[rate*start:rate*end]
        symbols=[r[12]+r[13] for r in part]
        residual=[r[2]+r[3]-r[5] for r in part]
        diagonal=[r[37] for r in part]
        vertical=[r[36] for r in part]
        yield [path.name.removesuffix('.texture.csv')+'.mp4',label,start,end,len(part),
               round(sum(symbols)/(end-start),1),max(symbols),round(sum(residual)/(end-start),1),
               round(sum(vertical)/(end-start),1),round(sum(diagonal)/(end-start),1)]

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    args=parser.parse_args()
    writer=csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow('movie scene start_s end_s frames coefficients_s max_coefficients_in_frame blocks_s vertical_s diagonal_s'.split())
    for record in csv.DictReader((Path(__file__).parent/'inputs.csv').read_text().splitlines()):
        path=args.directory/(Path(record['filename']).stem+'.texture.csv')
        writer.writerows(scene_rows(path,int(record['fps']),int(record['frames'])))
