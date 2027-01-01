# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
import argparse,subprocess,os
from transfer import generate
p=argparse.ArgumentParser()
p.add_argument('source',type=Path)
p.add_argument('out',type=Path)
p.add_argument('--compiler',default='g++')
a=p.parse_args()
src=a.source.read_text()
model=Path(__file__).with_name('transfer-host.cpp.in').read_text()
a.out.mkdir(exist_ok=False)
for mode in ['control','meter','wide']:
    text=generate(src,mode)
    block=text[text.index('struct Lane'):text.index('class Playback final')]
    code=model.replace('@LANE@',block.replace('Q:\\\\yt-cost.log',mode+'.txt')).replace('@CAP@','512' if mode=='wide' else '192')
    cp=a.out/(mode+'.cpp')
    cp.write_text(code)
    exe=(a.out/(mode+('.exe' if os.name=='nt' else ''))).resolve()
    subprocess.run([a.compiler,'-std=c++20','-O2','-pthread',str(cp),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True,timeout=30,cwd=a.out)
    if mode!='control':
        rows=(a.out/(mode+'.txt')).read_text().splitlines()
        assert len(rows)==3 and all(len(r.split())==9 for r in rows)
    print('PASS',mode,flush=True)
