# SPDX-License-Identifier: LGPL-2.1-or-later
"""Cross-check C line counters by explicit per-pixel enumeration."""
from pathlib import Path
from random import Random
from collections import Counter
import csv,struct,subprocess as sp,os
out=Path(os.environ['MV_OUT'])
exe=out/('lines.exe' if os.name=='nt' else 'lines')
r=Random(20270101)
stream=[]
for fr in range(1,5):
    for by in (0,1,7,13,44):
        for bx in range(80):
            x,y=r.randint(-81,81),r.randint(-81,81)
            if (bx%8)==0:x=y=0
            elif (bx%8)<4:x,y=(0,(1,-2,0,-6)[fr-1])
            stream.append((fr,bx,by,x,y,r.randint(0,63) if bx%11 else 0))
p=out/'line-test.bin'
p.write_bytes(struct.pack('<4i',1280,720,1280,640)+b''.join(struct.pack('<6h',*row) for row in stream))
header=next(csv.reader((out/'lines.csv').read_text().splitlines()))
values=sp.check_output([exe,'test',p],text=True).strip().split(',')
actual=dict(zip(header,values,strict=True))
counter=Counter()
last={}
guess={}
for fr,bx,by,dx,dy,cbp in stream:
    counter['calls']+=1
    ts=fr*65536+by*80+bx
    coords=[]
    for z in (0,1,2):
        n,width,height,div=(16,1280,720,2) if z==0 else (8,640,360,4)
        x,y=bx*n+dx//div,by*n+dy//div
        right=x+n-1+bool(dx%div)
        bottom=y+n-1+bool(dy%div)
        if x<0 or y<0 or right>=width or bottom>=height:break
        coords.append((z,x,y,right,bottom,n,width,height))
    if len(coords)<3:continue
    counter['ok']+=1;counter['coded']+=bool(cbp)
    counter['zero']+=not(dx or dy);counter['half']+=bool((dx|dy)&1)
    counter['large']+=abs(dx)+abs(dy)>=32
    moving=max(abs(dx),abs(dy))>=16
    for z,x,y,right,bottom,n,width,height in coords:
        counter['straddles']+=(right//32!=x//32)
        if not z:counter['wide']+=(right//8-x//8>1 or bottom//8-y//8>1)
        lines=set()
        for yy in range(y,bottom+1):
            fragments=set()
            counter['rows']+=1
            for xx in range(x,right+1):
                fragments.add(xx//8)
                lines.add(('raster',z,yy,xx//32))
                lines.add(('chen',z,yy//8,xx//8,yy%2))
                lines.add(('tile',z,yy//8,xx//8,(yy%8)//4))
            counter['fragments']+=len(fragments)
        likely=right%32<n
        counter['fresh_hints']+=n*int(likely and bool(cbp))
        counter['smart_hints']+=n*int((likely or moving) and bool(cbp))
        counter['allmb_hints']+=n*int(likely or moving)
        for line in lines:
            fmt=line[0]
            counter[fmt+'Cold']+=1
            gap=ts-last.get(line,0)
            last[line]=ts
            for depth in (1,4,8):
                if gap>depth:counter[fmt+str(depth)]+=1
            if fmt!='raster' or gap<=8:continue
            _,_,yy,col=line
            if z==0:counter['y']+=1
            if ts-guess.get(line,0)<=8:counter['stock']+=1
            if yy-y>=n:continue
            if col==right//32 and (moving or likely):counter['allmb']+=1
            if not cbp:continue
            counter['both']+=1
            if col==x//32:counter['left']+=1
            if col==right//32:
                counter['right']+=1;counter['alt']+=(yy-y)%2==0;counter['yright']+=not z
                counter['fresh']+=likely;counter['smart']+=moving or likely
        for i in range(1 if z else 4):
            px=x+(68 if z else 72)
            py=y+((bx%8) if z else 4*(bx%4))+i
            if px<width and py<height:
                guess['raster',z,py,px//32]=ts
                counter['stockhints']+=1
for k in header[3:]:
    if int(actual[k])!=counter[k]:raise RuntimeError((k,actual[k],counter[k]))
print('PASS',len(stream),'motion records',len(header)-3,'individual counters')
