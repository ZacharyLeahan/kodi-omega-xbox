#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Audit text results. With --exercise, run independent per-pixel geometry checks."""
from pathlib import Path
from collections import Counter, defaultdict, OrderedDict
import argparse, struct, subprocess
from study import HERE, N, TAGS, load, need, ints, compile_model


def audit(playback):
    report=HERE/"report"
    db={name:load(report/(name+".csv")) for name in ("shape","lines","coverage","strips","tiles","pressure")}
    need([len(rows) for rows in db.values()]==[2,14,54,80,56,10],"Rows")
    shape={r["trace"]:r for r in db["shape"]}
    phases=load(playback/"dispatch/report/requests.csv")
    loc={(r["trace"],r["order"]):r for r in load(playback/"p3/assembly/locality.csv")}
    for tag in TAGS:
        count=Counter()
        for r in phases:
            if r["trace"]!=tag:continue
            x,y,w,calls=ints(r,"x y width calls")
            key=("vertical" if not x else "horizontal" if not y else
                 "diagonal" if 2 in (x,y) else "odd_odd")
            count[key]+=w*w*calls
            count["requests"]+=calls
            count["pixels"]+=w*w*calls
        need(all(int(shape[tag][k])==v for k,v in count.items()),"Eligible phase mix")
        need(int(shape[tag]["full_shadow_B"])==2*N*int(shape[tag]["refs"]),"Build volume")
    lines={(r["trace"],r["layout"]):r for r in db["lines"]}
    for (tag,kind),r in lines.items():
        for name in ("after8","lru512","lru4096","set4"):
            need(int(r["saved_"+name+"_B"])==32*(int(lines[tag,"raster"][name])-int(r[name])),"Line budget")
    coverage={(r["trace"],r["policy"],r["method"]):r for r in db["coverage"]}
    for (tag,p,m),r in coverage.items():
        samples,ideal,row,whole=ints(r,"samples ideal hits whole")
        need(whole<=int(r["calls"]) and 0<=row<=ideal<=samples,"Hit bound")
        if p.startswith("signed"):
            order="V_first" if p=="signed_Vfirst" else "mixed_H_first"
            need(ints(loc[tag,order],"first_pass_samples immutable_ref")==[samples,ideal],"Earlier sample count")
        if p=="clip_both":
            for field in ("samples","ideal","hits","whole","delta_B"):
                need(int(r[field])==sum(int(coverage[tag,k,m][field]) for k in ("clip_V","clip_H")),"Clipped axes")
        extra=sum(ints(r,"payload_B integer_B mask_B"))-int(r["raw_saved_B"])-2*sum(ints(r,"diag_samples diag_hits"))
        need(int(r["delta_B"])==extra,"Overlap ledger")
    for r in db["strips"]:
        extra=sum(ints(r,"hits stored_B metadata_B integer_B"))-int(r["raw_saved_B"])
        need(extra==int(r["delta_B"]),"Strip ledger")
        if r["group"]=="1" and r["admit"]=="all":
            ref=coverage[r["trace"],r["policy"],"block"]
            need(ints(r,"hits whole")==ints(ref,"hits whole"),"Column/row dual")
    for r in db["tiles"]:
        new=sum(ints(r,"fill_source generated hits integer_read metadata_B"))
        need(new-int(r["raw"])==int(r["delta_B"]),"Tile ledger")
        need(int(r["net_samples"])==int(r["samples"])-int(r["generated"]),"Fill count")
    for r in db["pressure"]:
        raw,added,mask,alloc,dirty=ints(r,"raw derived mask alloc dirty")
        base=int(lines[r["trace"],"raster"]["lru4096"])*32
        need((raw+added+mask+dirty+alloc)*32-base==int(r["delta_B"]),"WB")
        need((raw+added+mask+dirty)*32-base==int(r["delta_no_alloc_B"]),"Fill sensitivity")
    print("PASS 216 aggregate rows and both historic overlap controls")


def synthetic(path,cc):
    need(not path.is_relative_to(HERE),"Use a fresh output outside this kit")
    path.mkdir(parents=True,exist_ok=False)
    exe=compile_model(path,cc)
    cases=[]
    for cur,ref,shift in [(2,1,0),(3,2,0),(3,1,1),(4,1,-1),(5,2,0)]:
        for phase in range(1,16):
            for side in (16,8):
                for avg in (0,1):
                    x,y=32*phase+shift,253+shift+8*avg
                    cases.append((cur,ref,x,y,side,phase,avg))
    for x,y in ((2,2),(1252,692),(1269,709)):
        cases.append((6,1,x,y,8,10,0))
    data=bytearray(struct.pack("<4I",len(cases),0,115,1))
    prior=set()
    lookup=Counter()
    stores=defaultdict(OrderedDict)
    for cur,ref,x,y,n,p,avg in cases:
        data.extend(struct.pack("<II",x|(y<<11)|(p<<21)|((n==16)<<25)|(avg<<26),(cur<<16)|ref))
        a,b=p%4,p//4
        support=set()
        filters=defaultdict(set)
        for j in range(y,y+n):
            for i in range(x,x+n):
                if a and b and 2 in (a,b):
                    for dy in range(-2,4):
                        for dx in range(-2,4):support.add((j+dy,i+dx))
                    for d in range(-2,4):
                        if a==2 and b!=2:filters["H"].add((j+d,i))
                        else:filters["V"].add((j,i+d))
                else:
                    if a:
                        filters["H"].add((j+(b==3),i))
                        for d in range(-2,4):support.add((j+(b==3),i+d))
                    if b:
                        filters["V"].add((j,i+(a==3)))
                        for d in range(-2,4):support.add((j+d,i+(a==3)))
        for axis,points in filters.items():
            hits={(v,u) for v,u in points if (ref,axis,v,u) in prior}
            lookup["samples"]+=len(points)
            lookup["ideal"]+=len(hits)
            lookup["whole"]+=points==hits
            lookup["hits"]+=sum(len({u for v,u in points if v==row})
                                 for row in {v for v,u in points}-{v for v,u in points-hits})
            prior.update((ref,axis,v,u) for v,u in points)
        lookup["support_bytes"]+=len(support)
        for name,w,h in [("raster",32,1),("chen8",8,4),("tile16x2",16,2),("tile8x4",8,4),("tile4x8",4,8)]:
            lines=dict.fromkeys((ref,(j//8)*2+j%2 if name=="chen8" else j//h,i//w) for j,i in sorted(support))
            lookup[name,"cold"]+=len(lines)
            for cap in (512,4096):
                cache=stores[name,cap]
                for sig in lines:
                    if sig in cache:cache.move_to_end(sig)
                    else:
                        lookup[name,"lru"+str(cap)]+=1
                        cache[sig]=1
                        if len(cache)>cap:cache.popitem(last=False)
    for tag in TAGS:(path/(tag+".requests")).write_bytes(data)
    subprocess.run([exe,path,path],check=True,timeout=60)
    for r in load(path/"layout.csv"):
        need(int(r["support_bytes"])==lookup["support_bytes"],"Source tap union")
        if r["layout"] in ("tight1280","raster16"):continue
        for key in ("cold","lru512","lru4096"):
            need(int(r[key])==lookup[r["layout"],key],"Cache footprint "+r["layout"])
    for r in load(path/"coverage.csv"):
        if r["policy"]=="signed_mixed" and r["method"]=="row":
            for key in ("samples","ideal","hits","whole"):
                need(int(r[key])==lookup[key],"Derived coverage "+key)
    print("PASS",len(cases),"independent synthetic requests with overlap, edge and generation checks")
    for label,offset,value in (("lost",4,1),("generation",20,0x20002),("support",16,10<<21)):
        bad=bytearray(data)
        struct.pack_into("<I",bad,offset,value)
        sub=path/label
        sub.mkdir()
        (sub/"match24.requests").write_bytes(bad)
        result=subprocess.run([exe,sub,sub],capture_output=True,timeout=10)
        need(result.returncode==3 and result.stderr.strip() in
             (b"Wrong recording",b"Bad key",b"Bad support"),"Expected rejection "+label)
    print("PASS rejection of lost records, self references and out-of-support motion")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--playback",type=Path,default=HERE.parent)
    p.add_argument("--exercise",type=Path)
    p.add_argument("--compiler",default="g++")
    a=p.parse_args()
    audit(a.playback)
    if a.exercise:synthetic(a.exercise.resolve(),a.compiler)
