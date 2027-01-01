# SPDX-License-Identifier: GPL-2.0-or-later
from pathlib import Path
import argparse,csv,hashlib,os,sys,subprocess,shutil,re
from dense import derive
HERE=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument("out",type=Path)
p.add_argument("films",type=Path)
p.add_argument("--vlc",type=Path,default=HERE.parent/"vlc")
p.add_argument("--deps",type=Path)
a=p.parse_args()
out=a.out.resolve()
out.mkdir(exist_ok=False)
ff=Path(os.environ["FFMPEG_HOST"]).resolve()
os.environ["MOVIE_TEST_OUT"]=str(out)
kit=a.vlc.resolve(strict=True)
sys.path.insert(0,str(kit))
import host,vlc
if a.deps:
    for stem in host.deps:
        dep=stem.replace("/","_")+".o"
        shutil.copy2(a.deps/dep,out/dep)
original=(ff/"libavcodec/mpeg4videodec.c").read_text()
book=(kit/"codebook.inc").read_text()
for tag in ("vlc","dense10","dense13"):
    src=out/(tag+".c")
    if tag=="vlc":
        src.write_text(vlc.derive(original),newline="\n")
        host.link(tag,src)
    else:
        long=tag=="dense13"
        text=derive(original,long)
        check=book.replace("key < 512","key < 272").replace("xbox_key(key)","key >> 3")
        if long:
            text=text.replace("    return mpeg4_decode_block_impl(ctx,block,n,1,0,0,0,prefix);",
                              (HERE/"tape.inc").read_text())
        src.write_text(text+"\n"+check,newline="\n")
        host.link(tag,src,["-DOMEGA_CHECK_VLC","-DOMEGA_MIN_BITS="+("13" if long else "10")]+(["-DOMEGA_WIDE"] if long else []))
    print("built",tag,flush=True)
def run(tag,source,start,duration,name):
    env=os.environ.copy()
    if tag=="dense13":env["DENSE_TAPE"]=str(out/(name+".private"))
    res=subprocess.run([out/(tag+".exe"),source,str(start),str(duration),"hash"],
                       cwd=out,capture_output=True,timeout=160,env=env)
    if res.returncode: raise ValueError((name,tag,res.returncode,res.stderr[-300:]))
    return res.stdout,res.stderr
files={row["filename"]:row for row in csv.DictReader((kit/"inputs.csv").open())}
with (out/"windows.csv").open("x",newline="") as f:
    w=csv.writer(f,lineterminator="\n")
    w.writerow(["movie","start_ms","duration_ms","frames","visible","rows"])
    for row in csv.DictReader((kit/"workload.csv").open()):
        if row["window_s"]!="1" or row["max_by"]!="coefficients": continue
        movie=row["movie"]
        source=a.films.resolve()/movie
        name=movie[0]+movie[-5]
        with source.open("rb") as stream:
            if hashlib.file_digest(stream,"sha256").hexdigest()!=files[movie]["sha256"]:
                raise ValueError("Unexpected source")
        start=int(float(row["start_s"])*1000)-500
        args=[source,start,2000,name]
        ref,meta=run("vlc",*args)
        for tag in ("dense10","dense13"):
            if run(tag,*args)!=(ref,meta):raise ValueError(("Picture mismatch",movie,tag))
        fields=dict(re.findall(r"(\w+)=(\S+)",meta.decode()))
        n=int(fields["frames"])
        assert n==len(ref.splitlines())
        w.writerow([movie,start,2000,n,fields["sha"],hashlib.sha256(ref.replace(b"\r\n",b"\n")).hexdigest()])
        f.flush()
        print("PASS",name,n,flush=True)
