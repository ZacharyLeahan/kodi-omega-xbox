# SPDX-License-Identifier: GPL-2.0-or-later
"""Check the ledger with the standard library. --work compares a fresh replay."""
from pathlib import Path
import argparse,csv,hashlib,json
from collections import Counter

HERE=Path(__file__).resolve().parent
REPORT=HERE/"report"
PINS=json.loads((HERE/"hashes.json").read_text())


def rows(path):
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def require(test,label):
    if not test:raise ValueError(label)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--vlc",type=Path,default=HERE.parent/"vlc")
    p.add_argument("--work",type=Path,help="Fresh proof.py output to compare")
    p.add_argument("--full",action="store_true",help="Require the complete stream run under --work")
    a=p.parse_args()
    vlc=a.vlc.resolve(strict=True)
    names=[Path(name).stem for name in PINS if name.endswith(".o")]
    cases=[Path(name).stem for name in PINS if name.endswith(".private")]
    require(len(names)==8 and len(cases)==9,"Input manifest")
    if a.work:
        for name,identity in PINS.items():
            folder="audit" if name.endswith(".privatebook") else "captures" if name.endswith(".private") else "obj"
            require(hashlib.sha256((a.work/folder/name).read_bytes()).hexdigest()==identity,name)
        paths=["audit/checks.csv","captures/windows.csv","counts.csv","work.csv"]
        if a.full:paths.append("audit/full.csv")
        for path in paths:
            require(rows(a.work/path)==rows(REPORT/Path(path).name),path)
        print("PASS identity and deterministic replay comparisons")
    table=rows(REPORT/"counts.csv")
    totals=Counter()
    require(len(table)==72,"Row count")
    for row in table:
        for key in ("instructions","conditional","reads","writes","esp_mem","calls","pushpop"):
            totals[row["arm"],key]+=int(row[key])
    by={(r["file"].split("-")[0],r["arm"]):r for r in table}
    stats=rows(REPORT/"work.csv")
    require([r["source"] for r in stats]==cases,"Movie order")
    for row in stats:
        tag=row["source"]
        for name in names:
            require(by[tag,name]["blocks"]==row["blocks"],"Capture size")
        control,pair=by[tag,"vlc"],by[tag,"densepair"]
        require(pair["calls"]==row["fallback_blocks"],"Fallback call frequency")
        require(sum(int(row[k]) for k in ("short","long","e1","e2","e3"))==int(row["symbols"]),"Symbol count")
        for key in ("instructions","conditional","reads","writes","esp_mem"):
            saved=100*(1-int(pair[key])/int(control[key]))
            require(f"{saved:.2f}"==row["saved_"+key+"_pct"],"Derived metric")
    for key,n in (("blocks",36039),("symbols",577366),("direct_tokens",532299),("fallback_blocks",2852)):
        require(sum(int(r[key]) for r in stats)==n,key)
    require(totals["vlc","instructions"]==19984735 and totals["densepair","instructions"]==14313496,"Instruction totals")
    for key in ("instructions","conditional","reads","writes","esp_mem","pushpop"):
        base,candidate=totals["vlc",key],totals["densepair",key]
        print(key,base,candidate,f"{100*(candidate/base-1):+.2f}%")
    times=rows(REPORT/"times.csv")
    require(len(times)==24 and {(t["source"],t["variant"]) for t in times}==
            {(m,n) for m in ("B3","S3","T3") for n in names},"Timer coverage")
    for item in times:
        require(item["match"]=="8" and 0<int(item["minimum"])<=float(item["median_tsc"])<=int(item["maximum"]),"Timer sample")
    checks=rows(REPORT/"checks.csv")
    require(len(checks)==18 and sum(int(r["frames"]) for r in checks)==1008,"Window coverage")
    fixtures=rows(vlc/"fixtures.csv")
    require(len(fixtures)==9,"Fixture count")
    for rec,expected in zip(checks,fixtures):
        require(rec["file"]==expected["fixture"]+".mp4" and rec["visible"]==expected["sha256"],"Fixture digest")
    windows=rows(REPORT/"windows.csv")
    require(len(windows)==9,"Capture count")
    for rec,win in zip(checks[9:],windows):
        require(list(rec.values())==list(win.values()),"Frame or timing digest")
    if a.work and not a.full:
        print("PASS selected window checks and 36,039 native block replays")
        return
    complete=rows(REPORT/"full.csv")
    require(len(complete)==9 and sum(int(r["frames"]) for r in complete)==173895,"Corpus size")
    expected=rows(vlc/"full.csv")
    require(len(expected)==9,"Full reference count")
    for r,ref in zip(complete,expected):
        require([r[k] for k in ("movie","frames","visible","rows")]==
                [ref[k] for k in ("movie","frames","yuv_sha256","timestamp_picture_adler_sha256")],"Full corpus digest")
    print("PASS 8 i686 reader records for each of 9 sources, 36,039 blocks, 577,366 symbols")
    print("PASS x64 model records for 1,008 selected frames and 173,895 full-stream frames")


if __name__=="__main__":
    main()
