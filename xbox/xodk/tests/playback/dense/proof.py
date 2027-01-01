# SPDX-License-Identifier: GPL-2.0-or-later
"""Run isolated host gates. No Xbox access, SDK installs or network requests."""
from pathlib import Path
import argparse,hashlib,json,os,subprocess,sys

HERE=Path(__file__).resolve().parent
PINS=json.loads((HERE/"hashes.json").read_text())


def run(name,*args):
    subprocess.run([sys.executable,"-B",HERE/(name+".py"),*args],check=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ff",type=Path,help="Configured n9.1 Xbox tree")
    p.add_argument("host",type=Path,help="Configured MinGW-w64 host tree")
    p.add_argument("films",type=Path,help="Q3/Q4/Q5 folder")
    p.add_argument("out",type=Path)
    p.add_argument("--vlc",type=Path,default=HERE.parent/"vlc")
    p.add_argument("--fixtures",type=Path,required=True)
    p.add_argument("--time",type=int,default=0,choices=range(17),metavar="0..16")
    p.add_argument("--full",action="store_true")
    a=p.parse_args()
    ff,host,films,kit,fixtures=[path.resolve(strict=True) for path in (a.ff,a.host,a.films,a.vlc,a.fixtures)]
    out=a.out.resolve()
    if any(out.is_relative_to(base) for base in (ff,host,films,kit,HERE,fixtures)):
        raise ValueError("Choose a new external build directory")
    out.mkdir(parents=True,exist_ok=False)
    os.environ.update(TEMP=str(out),TMP=str(out),TMPDIR=str(out),
                      FFMPEG_REF=str(ff),FFMPEG_HOST=str(host))
    os.environ.pop("DENSE_TAPE",None)
    os.environ.pop("DENSE_BOOKS",None)
    obj=out/"obj"
    audit=out/"audit"
    captures=out/"captures"
    native=out/"native"
    run("build",ff,obj,"--vlc",kit,"--all")
    run("kernel",obj)
    run("audit",audit,films,"--vlc",kit,"--fixtures",fixtures,*(["--full"] if a.full else []))
    run("host_proof",captures,films,"--vlc",kit,"--deps",audit)
    objects=[obj/name for name in PINS if name.endswith(".o")]
    run("reader",native,"--capture",captures,"--book",audit/"levels.privatebook",
        "--objects",*objects,"--time",str(a.time))
    run("counts",*sorted(native.glob("*-verify.exe")),"--out",out/"counts.csv")
    run("work",captures,out/"counts.csv",out/"work.csv")
    run("check","--vlc",kit,"--work",out,*(["--full"] if a.full else []))


if __name__=="__main__":
    main()
