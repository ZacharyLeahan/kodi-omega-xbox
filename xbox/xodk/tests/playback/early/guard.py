# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the host's ordinary surface geometry without the 1408-byte allocator."""
from pathlib import Path
import argparse
import csv
import os
import subprocess


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('host',type=Path)
    parser.add_argument('clips',nargs='+',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    options=parser.parse_args()
    host=options.host.resolve(strict=True)
    env=dict(os.environ,FAST_MODE='1',PATH=os.environ['MINGW_BIN']+os.pathsep+os.environ['PATH'])
    def call(name,clip,mask):
        return subprocess.check_output([host/(name+'.exe'),clip,'16',str(mask),'0'],
                                       text=True,cwd=host,env=env,stderr=subprocess.PIPE).splitlines()
    with options.out.open('x',newline='') as f:
        table=csv.writer(f,lineterminator='\n')
        table.writerow(['fixture','frames','mode','calls','usable','hints','sha256'])
        for path in options.clips:
            clip=path.resolve(strict=True)
            expected=call('stock',clip,0)[0].split(',')[-1]
            for mode in (2,3,4,5):
                raw=call('variant',clip,mode)
                sig=raw[0].split(',')[-1]
                v=list(map(int,raw[1].strip(',').split(',')))
                if sig!=expected or v[1]<=0 or v[5] or v[7]:
                    raise ValueError('Unexpected hint, inactive test or pixel mismatch')
                table.writerow([clip.stem,16,mode,v[1],v[5],v[7],sig])
    print('Verified ordinary host allocator bypass for',len(options.clips),'inputs')


if __name__=='__main__':
    main()
