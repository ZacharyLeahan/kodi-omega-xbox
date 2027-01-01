# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare aligned output windows against the unmodified n9.1 decoder."""
from pathlib import Path
import argparse,csv,hashlib,os,re,shutil,subprocess,sys
from couple import couple
from dense import HERE,checked

p=argparse.ArgumentParser(description=__doc__)
p.add_argument("out",type=Path)
p.add_argument("films",type=Path)
p.add_argument("--vlc",type=Path,default=HERE.parent/"vlc")
p.add_argument("--fixtures",type=Path)
p.add_argument("--deps",type=Path)
p.add_argument("--full",action="store_true")
a=p.parse_args()
out=a.out.resolve()
out.mkdir(exist_ok=False)
ff=Path(os.environ["FFMPEG_HOST"]).resolve()
os.environ["MOVIE_TEST_OUT"]=str(out)
kit=a.vlc.resolve(strict=True)
sys.path.insert(0,str(kit))
import host
if a.deps:
    for stem in host.deps:
        dep=stem.replace("/","_")+".o"
        shutil.copy2(a.deps/dep,out/dep)
original=(ff/"libavcodec/mpeg4videodec.c").read_text()
reference=out/"reference.c"
reference.write_text(original,newline="\n")
host.link("reference",reference)
book=checked((kit/"codebook.inc").read_text(),"key < 512","key < 272")
book=checked(book,"    return hits > 0 ? 0 : -5;", """    if (getenv("DENSE_BOOKS")) {
        FILE *rows = fopen("levels.privatebook","wb");
        if (!rows) return -7;
        for (int q=0;q<32;++q) {
            if (!ff_h263_rl_inter.rl_vlc[q] ||
                fwrite(ff_h263_rl_inter.rl_vlc[q],4,554,rows)!=554 ||
                fwrite(xbox_vlc[q],4,1552,rows)!=1552) return -8;
        }
        if (fclose(rows)) return -9;
    }
    return hits > 0 ? 0 : -5;""")
book=checked(book,"            ++hits;", """            ++hits;
            // Re-derive the first-escape magnitude increment directly
            // from the canonical codebook, including last vs not-last.
            const RLTable *r = &ff_h263_rl_inter;
            int maximum = 0;
            for (int n = 0; n < r->n; ++n) {
                if ((n >= r->last) != (v.run >= 192) || r->table_run[n] != ((v.run-1)&63)) continue;
                if (maximum < r->table_level[n]) maximum = r->table_level[n];
            }
            XboxVLC adj = xbox_vlc[q][1296+v.run];
            if (adj.bits || adj.run || adj.level != maximum * (q ? 2*q : 1))
                return -6;""")
source=out/"densepair.c"
source.write_text(couple(original)+"\n"+book,newline="\n")
host.link("densepair",source,["-DOMEGA_CHECK_VLC","-DOMEGA_WIDE","-DOMEGA_MIN_BITS=13"])


def run(name,path,start,duration):
    env=os.environ.copy()
    env.pop("DENSE_BOOKS",None)
    if name=="densepair" and not (out/"levels.privatebook").is_file():
        env["DENSE_BOOKS"]="1"
    job=subprocess.run([out/(name+".exe"),path,str(start),str(duration),"hash"],cwd=out,
                       capture_output=True,env=env,timeout=900,creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if job.returncode: raise ValueError((job.args[:2],job.returncode,job.stderr[-250:]))
    spec=dict(re.findall(r"(\w+)=(\S+)",job.stderr.decode()))
    sha=hashlib.sha256(job.stdout.replace(b"\r\n",b"\n")).hexdigest()
    if len(job.stdout.splitlines())!=int(spec["frames"]):raise ValueError("Wrong number of timestamps")
    return spec["frames"],spec["sha"],sha


def check(source,start,duration):
    base=run("reference",source,start,duration)
    candidate=run("densepair",source,start,duration)
    if base!=candidate:raise ValueError(("Decoder output differs",source,base,candidate))
    return candidate


with (out/"checks.csv").open("x",newline="") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow(["file","start_ms","duration_ms","frames","visible","rows"])
    if a.fixtures:
        for row in csv.DictReader((kit/"fixtures.csv").open()):
            stem=row["fixture"]
            source=(a.fixtures/(stem+".mp4")).resolve(strict=True)
            result=check(source,0,3000)
            w.writerow([source.name,0,3000,*result]);f.flush()
            print("PASS",stem,result[0],flush=True)
    inputs={r["filename"]:r for r in csv.DictReader((kit/"inputs.csv").open())}
    for row in csv.DictReader((kit/"workload.csv").open()):
        if row["window_s"]!="1" or row["max_by"]!="coefficients":continue
        source=(a.films/row["movie"]).resolve(strict=True)
        with source.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest()!=inputs[source.name]["sha256"]:
                raise ValueError("Input identity mismatch")
        start=int(float(row["start_s"])*1000)-500
        result=check(source,start,2000)
        w.writerow([source.name,start,2000,*result]);f.flush()
        print("PASS",source.name,result[0],flush=True)
if not (out/"levels.privatebook").is_file():
    raise ValueError("No canonical VLC tables were captured")
if a.full:
    with (out/"full.csv").open("x",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["movie","frames","visible","rows"])
        for row in csv.DictReader((kit/"full.csv").open()):
            source=(a.films/row["movie"]).resolve(strict=True)
            result=run("densepair",source,0,10000000)
            if result!=(row["frames"],row["yuv_sha256"],row["timestamp_picture_adler_sha256"]):
                raise ValueError(("Reference digest mismatch",source))
            w.writerow([source.name,*result]);f.flush()
            print("PASS full",source.name,result[0],flush=True)
