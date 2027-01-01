#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Replay the two v1 request captures without touching compressed media or a decoder."""
from pathlib import Path
import argparse, csv, hashlib, os, subprocess
from collections import defaultdict

HERE=Path(__file__).resolve().parent
N=1280*720
TAGS=("match24","match25")


def need(ok,what):
    if not ok:raise ValueError(what)


def load(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def save(path,rows):
    with path.open("x",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def digest(path):
    with path.open("rb") as stream:return hashlib.file_digest(stream,"sha256").hexdigest()


def verify_inputs(base,src):
    expected=load(base/"dispatch/report/traces.csv")
    need([r["trace"] for r in expected]==list(TAGS),"Trace list")
    for row in expected:
        need(digest(src/(row["trace"]+".requests"))==row["source"],"Unexpected request bytes")
    for ext in ("exe","xbe"):
        need(digest(src/("probeCombo."+ext))==expected[0][ext],"Unexpected probe "+ext)


def group(table,*cols):
    groups=defaultdict(list)
    for r in table:groups[tuple(r[k] for k in cols)].append(r)
    return groups


def ints(r,keys):
    return [int(r[k]) for k in keys.split()]


def pct(a,b):
    return round(100*a/b,3) if b else ""


def summarize(base,work,out):
    ref=base/"p3/assembly"
    dispatch=base/"dispatch/report"
    shape={r["trace"]:r for r in load(work/"geometry.csv")}
    phases=load(work/"phase.csv")
    canonical=load(dispatch/"requests.csv")
    need(phases==[{k:r[k] for k in phases[0]} for r in canonical],"Phase counts differ")
    locality={(r["trace"],r["order"]):r for r in load(ref/"locality.csv")}
    for r in load(dispatch/"traces.csv"):
        h=shape[r["trace"]]
        need(ints(h,"frames requests pixels")==ints(r,"pictures eligible pixels"),"Geometry mismatch")
        need(sum(ints(h,"vertical horizontal odd_odd diagonal"))==int(h["pixels"]),"Phase total")
    runs={(r["tag"],r["mask"]):int(r["ms"]) for r in load(ref/"runs.csv")}
    timing={ints_key(r):float(r["base_cycles"]) for r in load(ref/"cycles.csv")
            if r["stride"]=="1408" and r["plane"]=="luma" and r["alignment"] in ("0","-1")}
    layouts=load(work/"layout.csv")
    raster={r["trace"]:r for r in layouts if r["layout"]=="raster"}
    for r in layouts:
        tag=r["trace"]
        base_line=raster[tag]
        need(r["support_bytes"]==base_line["support_bytes"],"Source shape mismatch")
        need(int(r["unique"])<=int(r["lru4096"])<=int(r["lru512"])<=int(r["cold"]),"LRU order")
        for k in ("after8","lru512","lru4096","set4"):
            r["saved_"+k+"_B"]=32*(int(base_line[k])-int(r[k]))
        r["lazy_shadow_B"]=int(r["unique"])*64 if r["layout"].startswith(("tile","chen")) else 0
    geometry=[]
    for tag,h in shape.items():
        geometry.append(dict(**h,control_ms=runs[tag,"0"],mixed_ms=runs[tag,"1"],
                             scratch_B=2*int(raster[tag]["support_bytes"]),
                             full_shadow_B=2*N*int(h["refs"]),active_shadow_B=N*int(h["max_live"])))
    rows=load(work/"coverage.csv")
    breakdown=group(load(work/"credit.csv"),"trace","policy")
    cov=[]
    check={}
    for row in rows:
        tag,p,m=row["trace"],row["policy"],row["method"]
        calls,samples,ideal,hits,whole,planes,bpp,reads,writes,source,blend=ints(row,
            "requests samples ideal hits whole planes bpp mask_reads mask_updates source_saved integer_read")
        group_rows=breakdown[tag,p]
        for k in ("samples","ideal",m):
            expected=hits if k==m else int(row[k])
            need(sum(int(r[k]) for r in group_rows)==expected,"Coverage breakdown")
        if p.startswith("signed"):
            prev=locality[tag,"V_first" if p=="signed_Vfirst" else "mixed_H_first"]
            need([samples,ideal]==ints(prev,"first_pass_samples immutable_ref"),"Signed overlap invariant")
        check[tag,p,m]=whole,hits
        # All eligible references are charged one map clear, including the
        # selected-admission cases. The in-flight current frame is excluded.
        live,refs=ints(shape[tag],"max_live refs")
        metadata=4*(reads+writes)+planes*refs*N//8
        # Give diagonal data the benefit of replacing the existing 16-bit
        # scratch. A miss still writes and reads once, a hit avoids a write.
        # Accounting below starts with one access per signed sample.
        diag=diag_hit=0
        if p.startswith("signed"):
            for r in group_rows:
                ph=int(r["phase"])
                if ph in (9,10,11) or (ph in (6,14) and (p=="signed_mixed" or r["axis"]=="V")):
                    diag+=int(r["samples"])
                    diag_hit+=int(r[m])
        payload=samples*bpp
        extra=metadata+payload+blend-source
        if diag:extra-=2*(diag+diag_hit)
        vals=credit(group_rows,m,timing,runs[tag,"0" if p=="signed_Vfirst" else "1"])
        cov.append(dict(trace=tag,policy=p,method=m,calls=calls,samples=samples,ideal=ideal,
                        quad=row["chunk4"],octet=row["chunk8"],hits=hits,whole=whole,
                        hit_runs=row["hit_runs"],miss_runs=row["miss_runs"],active_B=live*planes*(N*bpp+N//8),
                        raw_saved_B=source,integer_B=blend,payload_B=payload,mask_B=metadata,
                        diag_samples=diag,diag_hits=diag_hit,delta_B=extra,**vals))
    for (tag,p,m),(whole,hits) in check.items():
        need(check[tag,p,"block"][1]<=check[tag,p,"run4"][1]<=check[tag,p,"row"][1],"Run nesting")
    pressure=load(work/"pressure.csv")
    for r in pressure:
        tag,p=r["trace"],r["policy"]
        if p=="future_known":p="signed_mixed"
        record,=[item for item in cov if (item["trace"],item["policy"],item["method"])==(tag,p,"row")]
        base_bytes=32*int(raster[tag]["lru4096"])
        elapsed=runs[tag,"1"]
        gross=record["spread_pct"]
        margin_ms=max(0,(gross-5)*elapsed/100)
        r["baseline_B"]=base_bytes
        r["delta_B"]=int(r["traffic_B"])-base_bytes
        r["delta_no_alloc_B"]=int(r["no_alloc_B"])-base_bytes
        r["gross_spread_pct"]=gross
        r["budget_ms"]=round(margin_ms,3)
        for field in ("delta_B","delta_no_alloc_B"):
            r[field+"_per_ns"]=round(r[field]/(margin_ms*1e6),3) if margin_ms else ""
    masks=[]
    for (tag,p,g,admit),parts in group(load(work/"stripes.csv"),"trace","policy","group","admit").items():
        total=lambda k:sum(int(r[k]) for r in parts)
        hits,whole,samples,rd,wr,written,source,blend=(total(k) for k in "hits whole samples reads writes stored saved blend".split())
        if g=="1" and admit=="all":need((whole,hits)==check[tag,p,"block"],"Stripe control")
        need(hits<=check[tag,p,"block"][1],"Invalid stripe hit")
        map_bytes=int(parts[0]["map_bytes"])
        meta=4*(rd+wr)+int(shape[tag]["refs"])*map_bytes
        saving=credit(parts,"hits",timing,runs[tag,"1"])
        masks.append(dict(trace=tag,policy=p,group=g,admit=admit,calls=total("calls"),samples=samples,
                          whole=whole,hits=hits,hit_pct=pct(hits,samples),map_B=map_bytes,
                          active_B=(N+map_bytes)*int(shape[tag]["max_live"]),reads=rd,writes=wr,
                          stored_B=written,raw_saved_B=source,integer_B=blend,metadata_B=meta,
                          delta_B=meta+hits+written+blend-source,**saving))
    tiles=load(work/"clipped.csv")
    for r in tiles:
        n,samples,cap,probes,fills,generated,raw,source,hits,blend=ints(r,
            "width samples capacity probes fills generated raw fill_source hits integer_read")
        area=n*int(r["height"])
        tag=r["trace"]
        # Generational u32 tags in finite stores. A byte of validity per tile
        # and plane in a persistent cache, cleared on allocation reuse.
        if cap:
            metadata=4*(probes+fills+cap//area)
            active=cap+4*(cap//area)
        else:
            metadata=probes+fills+N//area*int(shape[tag]["refs"])
            active=(N+N//area)*int(shape[tag]["max_live"])
        need(0<=hits<=samples and generated>=samples-hits,"Impossible canonical tile")
        r.update(active_B=active,metadata_B=metadata,net_samples=samples-generated,
                 delta_B=source+generated+hits+blend+metadata-raw)
    out.mkdir(exist_ok=False)
    for name,table in (("shape",geometry),("lines",layouts),("coverage",cov),("strips",masks),
                       ("tiles",tiles),("pressure",pressure)):
        save(out/(name+".csv"),table)


def ints_key(r):
    return tuple(ints(r,"width avg phase alignment"))


def credit(rows,quantity,timing,ms):
    # A scale comparison only. Charge the full isolated axial filter
    # microbenchmark to every saved first-pass sample, even in combined paths.
    hits=sum(int(r[quantity]) for r in rows)
    budget=ms*733000
    cols={"cycles_for_5pct":round(budget*0.05/hits,3) if hits else ""}
    for pos,key in ((0,"hot"),(-1,"spread")):
        cycles=0.0
        for r in rows:
            w,avg,p=ints(r,"width avg phase")
            axis=r.get("axis","V" if r["policy"]=="clip_V" else "H")
            if p%4 and p//4:p=8 if axis=="V" else 2
            cycles+=timing[w,avg,p,pos]*int(r[quantity])/(w*w)
        cols[key+"_pct"]=pct(cycles,budget)
    return cols


def compile_model(work,cc):
    exe=work/("overlap.exe" if os.name=="nt" else "overlap")
    env=dict(os.environ,TMP=str(work),TEMP=str(work),TMPDIR=str(work))
    subprocess.run([cc,"-O2","-std=c++17","-Wall","-Wextra","-Werror",
                    HERE/"overlap.cpp","-o",exe],cwd=work,env=env,check=True)
    return exe


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("traces",type=Path)
    p.add_argument("work",type=Path)
    p.add_argument("--playback",type=Path,default=HERE.parent)
    p.add_argument("--compiler",default="g++")
    a=p.parse_args()
    base=a.playback.resolve(strict=True)
    src=a.traces.resolve(strict=True)
    work=a.work.resolve()
    need(not any(work.is_relative_to(x) for x in (src,HERE,base)),"Choose separate output")
    verify_inputs(base,src)
    work.mkdir(parents=True,exist_ok=False)
    exe=compile_model(work,a.compiler)
    subprocess.run([exe,src,work],cwd=work,check=True,timeout=180)
    summarize(base,work,work/"report")
    for path in sorted((work/"report").glob("*.csv")):
        print(path.name,len(load(path)),digest(path))
        recorded=HERE/"report"/path.name
        if recorded.exists():need(load(recorded)==load(path),"Report changed "+path.name)


if __name__=="__main__":
    main()
