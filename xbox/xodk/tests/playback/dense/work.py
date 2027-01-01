# SPDX-License-Identifier: GPL-2.0-or-later
"""Count symbol mix and compare exact i686 work with prefix coverage."""
import argparse,csv,hashlib,json,struct
from collections import Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent


def mix(data):
    prefix=struct.unpack_from("<1296I",data,2544)
    tally=Counter()
    def decode(word):
        token=prefix[word>>22]
        if not token&255 and word>>19<272:
            token=prefix[1024+(word>>19)]
        return token
    for off in range(7728,len(data),404):
        pos,end,last,bits,n=struct.unpack_from("<5I",data,off)
        raw=data[off+20:off+276]
        fallback=False
        second=False
        tally["blocks"]+=1
        while pos<end:
            word=int.from_bytes(raw[pos>>3:(pos>>3)+4],"big")<<(pos&7)&0xffffffff
            token=decode(word)
            length=token&255
            label="short" if length<=10 else "long"
            if not length:
                if word>>23==15:
                    label="e3"
                    length=30
                else:
                    if word>>24==6:
                        label="e1"
                        skip=8
                    elif word>>23==14:
                        label="e2"
                        skip=9
                    else:raise ValueError("Malformed sample")
                    length=decode(word<<skip&0xffffffff)&255
                    if not length:raise ValueError("Unresolved escape")
                    length+=skip
            if not fallback:
                if label in ("e2","e3") or ((not second or label=="e1") and pos>bits-32):
                    tally["fallback_blocks"]+=1
                    fallback=True
                else:
                    tally["direct_tokens"]+=1
                    if not second:tally["reservoir"]+=1
                    if label=="e1":tally["reload"]+=1
                    if second and label=="short":tally["primary_pairs"]+=1
                    second=not second and label=="short"
            tally[label]+=1
            tally["symbols"]+=1
            pos+=length
        if pos!=end:raise ValueError("Wrong terminal bit")
    return tally


def report(capture,counts,out):
    pins=json.loads((HERE/"hashes.json").read_text())
    with counts.open() as f:
        table={(r["file"].split("-")[0],r["arm"]):r for r in csv.DictReader(f)}
    fields="blocks symbols short long e1 e2 e3 direct_tokens primary_pairs fallback_blocks reservoir reload".split()
    metrics="instructions conditional reads writes esp_mem".split()
    with out.open("x",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["source",*fields,*["saved_"+k+"_pct" for k in metrics]])
        for name,identity in sorted(pins.items()):
            if not name.endswith(".private"):continue
            path=capture/name
            data=path.read_bytes()
            if hashlib.sha256(data).hexdigest()!=identity:raise ValueError("Unknown capture")
            tally=mix(data)
            tag=path.stem
            base=table[tag,"vlc"]
            pair=table[tag,"densepair"]
            if int(pair["blocks"])!=tally["blocks"] or int(pair["calls"])!=tally["fallback_blocks"]:
                raise ValueError(("C fallback count mismatch",tag))
            saved=[f"{100*(1-int(pair[k])/int(base[k])):.2f}" for k in metrics]
            w.writerow([tag,*(tally[field] for field in fields),*saved])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture",type=Path)
    p.add_argument("counts",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    report(a.capture,a.counts,a.out)
