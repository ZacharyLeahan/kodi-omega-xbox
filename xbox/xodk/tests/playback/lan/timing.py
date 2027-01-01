# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline paired scanout timing, sample-table and final HTTP write analysis.
No contact with the console. The wall-clock timestamps in lan.log are socket
write completion times, not packet timings or proof of receive timestamps.
"""
import argparse, csv, hashlib, json, struct
from pathlib import Path

def boxes(data):
    at=0
    while at<len(data):
        size,name=struct.unpack_from('>I4s',data,at)
        assert size>=8 and at+size<=len(data)
        yield name.decode('ascii'),data[at+8:at+size]
        at+=size

def table(path):
    with path.open('rb') as f:
        while True:
            size,name=struct.unpack('>I4s',f.read(8))
            if size==1:size=struct.unpack('>Q',f.read(8))[0]-8
            assert size>=8
            if name==b'moov':
                assert size<=128*1024**2
                moov=f.read(size-8)
                break
            f.seek(size-8,1)
    for name,track in boxes(moov):
        if name!='trak':continue
        mdia=dict(boxes(dict(boxes(track))['mdia']))
        if mdia['hdlr'][8:12]!=b'vide':continue
        stbl=dict(boxes(dict(boxes(mdia['minf']))['stbl']))
        assert 'ctts' not in stbl
        default,n=struct.unpack_from('>II',stbl['stsz'],4)
        sizes=[default]*n if default else struct.unpack_from(f'>{n}I',stbl['stsz'],12)
        stsc=list(struct.iter_unpack('>III',stbl['stsc'][8:]))
        key='stco' if 'stco' in stbl else 'co64'
        offsets=list(struct.iter_unpack('>I' if key=='stco' else '>Q',stbl[key][8:]))
        j=k=0
        result=[]
        for i,(location,) in enumerate(offsets,1):
            if j+1<len(stsc) and stsc[j+1][0]==i:j+=1
            for _ in range(stsc[j][1]):
                result.append((location,sizes[k]))
                location+=sizes[k]
                k+=1
        assert k==n and max(p+s for p,s in result)<=path.stat().st_size
        return result
    raise ValueError('No progressive video')



FIELDS = """MAGIC WATCH W H FPS1000 HZ OPENMS RUNMS PLAYMS ENDMS CLOSEMS IDLE0
IDLE1 KIB0 KIBMIN KIB1 DECODED RENDERED QUEUE_DRY OVERRUN LATE SAMPLES
FINISHED DRAWS LOST SEEK SEEKMS SEEKPTS SEEKDRAW SWAPFAIL AUDIO0 AUDIO1
DROP0 DROP1 LIMIT PRE HIGH MAXREAD READMS READCOUNT MAXDECODE VIDEOMS
AUDIOMS SOURCE APUFRAME0 ABI APUFRAME1 APUHZ PENDING MAXQUEUED CHUNK
FRAME0 FRAME1 OPEN0 OPEN1 DIRECT DETOUR REQUEST SHORTREAD MISSING READERR
MIXRATE MICROS POST""".split()
MIB=2**20
SOURCES = {"B3":"Big-Buck-Bunny-1280x720-30-Q3.mp4","S3":"Sintel-1280x546-24-Q3.mp4"}
ZONES = {"B3":[(420,452),(539,570),(582,608)], "S3":[(840,875)]}
HOT = {"B3":[(543+1/30,562+1/30),(586,605),(594.7,604.7),(599.7,600.7)],
       "S3":[(848,867),(852,857),(864,868)]}

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def load(p,media):
    meta=json.loads(p.with_suffix(".json").read_text())
    data=p.with_suffix(".bin").read_bytes()
    assert meta["trace_sha256"]==hashlib.sha256(data).hexdigest() and meta["media"]==media
    hdr=dict(zip(FIELDS,struct.unpack_from("<64I",data)))
    assert hdr["MAGIC"]==0x464d4f31 and hdr["ABI"]==36 and hdr["FINISHED"]
    assert not any(hdr[k] for k in ("LOST","SEEK","SWAPFAIL","PENDING","OVERRUN","LATE","READERR"))
    rows=list(struct.iter_unpack("<9I",data[256:]))
    fps=hdr["FPS1000"]/1000
    assert len(rows)==meta["expected"]==hdr["DRAWS"]==hdr["DECODED"]==hdr["RENDERED"]
    assert len(set(x[5] for x in rows))==len(rows) and len(set(x[6] for x in rows))==len(rows)
    assert all(abs(i*1e6/fps-r[0])<1.1 and r[5] and r[6] for i,r in enumerate(rows))
    assert all(a[6]<b[6] for a,b in zip(rows,rows[1:]))
    return meta,hdr,rows

def windows(which,off,fps,a,b,l,n,parts):
    for label,left,right in parts:
        i=round(left*fps)
        j=round(right*fps)
        assert 0<=i<j<len(a)
        rows=dict(code=which,label=label,start_s=i/fps,end_s=j/fps,intervals=j-i,
                  MiB=(off[j]-off[i])/MIB,MiB_s=(off[j]-off[i])*fps/(j-i)/MIB)
        for name,data in (("disk",a),("lan",b)):
            first,last=data[i],data[j]
            elapsed=(last[1]-first[1])/1000
            idle=(last[2]-first[2])/1000
            mediaElapsed=(last[3]-first[3])/1e6
            shown=(last[6]-first[6])/60
            rows[name+"_fps"]=(j-i)/shown
            rows[name+"_busy_s"]=elapsed-idle
            rows[name+"_idle_s"]=idle
            rows[name+"_vblank_s"]=shown
            rows[name+"_sync_deficit_s"]=elapsed-mediaElapsed
            rows[name+"_holds_gt_50ms"]=sum(y[6]-x[6]>3 for x,y in zip(data[i:j],data[i+1:j+1]))
        rows["delta_cpu_s"]=rows["lan_busy_s"]-rows["disk_busy_s"]
        rows["delta_vblank_s"]=rows["lan_vblank_s"]-rows["disk_vblank_s"]
        rows["delta_sync_s"]=rows["lan_sync_deficit_s"]-rows["disk_sync_deficit_s"]
        rows["delta_cpu_ms_MiB"]=rows["delta_cpu_s"]*1e3/rows["MiB"]
        for cap in (2,12,20):
            # An ideal fully primed buffer with no refill. Read ahead differs
            # from demux consumption, so report byte coverage in source time.
            rows[f"full_{cap}_MiB_s"]=max(k-i for k in range(i,j+1) if off[k]-off[i]<=cap*MIB)/fps
        yield rows

def stats(which,m,h,r):
    return dict(code=which,media=m["media"],xbe=m["xbe"],frames=h["DRAWS"],
                free_min_mib=h["KIBMIN"]/1024,frame_limit=h["LIMIT"],pre_ms=h["PRE"]*1000/h["HZ"],
                high_ms=h["HIGH"]*1000/h["HZ"],max_queue_ms=h["MAXQUEUED"]*1000/h["HZ"],
                app_dry=h["QUEUE_DRY"],mixer_missing=h["MISSING"],mixer_short=h["SHORTREAD"],
                mixer_deficit_s=h["MISSING"]/h["MIXRATE"],apu_underruns=h["AUDIO1"]-h["AUDIO0"],
                apu_drop=h["DROP1"]-h["DROP0"],demux_max_ms=h["MAXREAD"],demux_total_s=h["READMS"]/1e3,
                demux_n=h["READCOUNT"],video_total_s=h["VIDEOMS"]/1e3,audio_total_s=h["AUDIOMS"]/1e3,
                open_to_run_ms=h["RUNMS"]-h["OPENMS"],run_to_play_ms=h["PLAYMS"]-h["RUNMS"],
                open_to_end_s=(h["ENDMS"]-h["OPENMS"])/1e3,
                first_last_vblank_s=(r[-1][6]-r[0][6])/60)

def writes(evidence,file,meta,h,r,off):
    started=meta["started"]
    records=[]
    for ln in (evidence/"lan.log").read_text().splitlines():
        if file.name not in ln: continue
        ts,name,lo,hi,unwritten=ln.split()
        t=float(ts)-started
        if t<0 or t>=meta["completion"][-1][0]: continue
        assert name==file.name and int(hi)+1==file.stat().st_size
        records.append((t, int(lo),int(hi)+1-int(lo)-int(unwritten),int(unwritten)))
    assert len(records)==3 and records[1][3]==0 and all(x[1]==0 for x in records)
    t=records[1][0]
    # Relative host stamp minus measured console open-to-end. Console open
    # is asynchronous; this does not measure the exact bytes in the ring.
    delta=(h["ENDMS"]-h["OPENMS"])/1000-t
    return dict(code=meta["code"],probe0_s=records[0][0],probe0_written=records[0][2],
                full_write_s=t,full_written=records[1][2],probe1_s=records[2][0],
                probe1_written=records[2][2],open_to_end_minus_full_write_s=delta)

def save(out,name,records):
    with (out/name).open("x",newline="") as f:
        w=csv.DictWriter(f,list(records[0]))
        w.writeheader()
        for row in records:
            w.writerow({k:round(v,6) if isinstance(v,float) else v for k,v in row.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("evidence","media","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--films",nargs="+",choices=SOURCES,default=list(SOURCES))
    opt=p.parse_args()
    opt.out.mkdir(parents=True,exist_ok=False)
    full=[]; scenes=[]; seconds=[]; requests=[]
    for code in opt.films:
        video=opt.media/SOURCES[code]
        media=digest(video)
        off=[r[0] for r in table(video)]
        assert off==sorted(off)
        local,l,a=load(opt.evidence/("fullL"+code),media)
        net,n,b=load(opt.evidence/("fullN"+code),media)
        assert len(a)==len(b)==len(off) and local["xbe"]==net["xbe"]
        assert l["FPS1000"]==n["FPS1000"] and n["FPS1000"] in (24000,30000)
        fps=n["FPS1000"]//1000
        full.extend([stats("L"+code,local,l,a),stats("N"+code,net,n,b)])
        requests.append(writes(opt.evidence,video,net,n,b,off))
        parts=[("full",0,(len(a)-1)/fps)]
        parts.extend(("zone",lo,hi) for lo,hi in ZONES[code])
        parts.extend(("hot",lo,hi) for lo,hi in HOT[code])
        rows=list(windows(code,off,fps,a,b,l,n,parts))
        scenes.extend(rows)
        seconds.extend(windows(code,off,fps,a,b,l,n,
                               (("second",i,i+1) for i in range((len(a)-1)//fps))))
        for row in rows:
            print(code,row["label"],round(row["start_s"],3),round(row["end_s"],3),
                  "MiB",round(row["MiB"],3),
                  "idle-disk",round(row["disk_idle_s"],3),"idle-LAN",round(row["lan_idle_s"],3),
                  "delta CPU",round(row["delta_cpu_s"],3),"delta scanout",round(row["delta_vblank_s"],3),
                  "delta software clock", round(row["delta_sync_s"],3))
        print("Zones vs full in extra VBlank slots",
             round(sum(r["delta_vblank_s"]*60 for r in rows if r["label"]=="zone")),
             round(rows[0]["delta_vblank_s"]*60))
    for name,records in [("full.csv",full),("windows.csv",scenes),("seconds.csv",seconds),("server.csv",requests)]:
        save(opt.out,name,records)

if __name__=="__main__":
    main()
