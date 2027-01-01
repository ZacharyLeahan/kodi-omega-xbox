# SPDX-License-Identifier: LGPL-2.1-or-later
"""Build a pinned replacement for FFmpeg n9.1 mpeg4videodec.o outside the SDK."""
from pathlib import Path
import argparse, hashlib, json, subprocess, sys
import dense, front, escape, couple, reference

HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/"hashes.json").read_text())


def check(path):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=PINS[path.name]:
        raise ValueError(("Unexpected output identity",path.name))


def build(ff,out,kit,all_variants=False):
    source=(ff/"libavcodec/mpeg4videodec.c").read_text()
    if hashlib.sha256(source.encode()).hexdigest()!=dense.FILE:
        raise ValueError("Requires FFmpeg n9.1")
    if any(out.is_relative_to(base) for base in (ff,kit,HERE)):
        raise ValueError("Choose a separate output directory")
    out.mkdir(exist_ok=False,parents=True)
    sys.path.insert(0,str(kit))
    variants={
        "stock":reference.generate,
        "dense10":lambda s:dense.derive(s,False),
        "dense13":lambda s:dense.derive(s,True),
        "densefront":front.make,
        "denseescape":escape.escaped,
        "densepair":couple.couple,
    }
    if all_variants:
        for tag in ("vlc","twin"):
            subprocess.run([sys.executable,"-B",kit/"build.py",ff,out,"--variant",tag],check=True)
            check(out/(tag+".o"))
    for tag,generate in variants.items():
        if tag!="densepair" and not all_variants:continue
        src=out/(tag+".c")
        src.write_text(generate(source),newline="\n")
        check(src)
        check(dense.target(ff,out,src))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ff",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--vlc",type=Path,default=HERE.parent/"vlc")
    p.add_argument("--all",action="store_true",help="Include the seven host validation controls")
    a=p.parse_args()
    build(a.ff.resolve(strict=True),a.out.resolve(),a.vlc.resolve(strict=True),a.all)
