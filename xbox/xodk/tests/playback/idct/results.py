# SPDX-License-Identifier: LGPL-2.1-or-later
from pathlib import Path
import csv,struct,statistics as st,hashlib,os
here=Path(__file__).resolve().parent
def sec(path):
    blob=path.read_bytes()
    assert int.from_bytes(blob[:2],'little')==0x14c
    d={}
    for j in range(int.from_bytes(blob[2:4],'little')):
        i=20+j*40
        label,_,_,size,offset=struct.unpack_from('<8sIIII',blob,i)
        d[label.rstrip(b'\0')]=blob[offset:offset+size]
    return d
ref=sec(Path(os.environ['FFMPEG_REF'])/'libavcodec/x86/xbox_idct.o')
base=sec(here/'base.o')
for key in (b'.text',b'.rdata'):
    assert ref[key].rstrip(b'\0')==base[key].rstrip(b'\0'),key
print('Reassembled MMX .text and .rdata match unrelocated reference minus zero padding.')
print("window op count DC% flat% all3% avgNz")
windows=sorted(here.glob('*.raw'))
with (here/'counts.csv').open('w',newline='') as file:
    w=csv.writer(file)
    w.writerow(['window','op','calls','dc','flat','all3','average_nonzero','mask0','mask1','mask2','mask3','mask4','mask5','mask6','mask7'])
    for path in windows:
        for mode,*r in csv.reader(path.with_suffix('.csv').read_text().splitlines()):
            t=list(map(int,r))
            assert len(t)==56 and sum(t[16:24])==t[0]
            values=[path.stem,mode,t[0],t[1],t[48],t[23],round(t[7]/t[0],4),*t[16:24]]
            w.writerow(values)
            print(*values[:3],*[round(x/t[0]*100,2) for x in values[3:6]],values[6])
with (here/'timings.csv').open('w',newline='') as file:
    w=csv.writer(file)
    w.writerow(['variant','text','window','mode','median_ref_over_new','min','max'])
    for path in sorted(here.glob('*.ticks')):
        array=struct.iter_unpack('<II',path.read_bytes())
        for win in windows:
            for op in ('add','put','combined'):
                v=[x/y for x,y in [next(array) for _ in range(13)]]
                w.writerow([path.stem,len(sec(path.with_suffix('.o'))[b'.text']),win.stem,op,*[round(q,4) for q in (st.median(v),min(v),max(v))]])
        assert not list(array)
