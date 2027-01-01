# SPDX-License-Identifier: GPL-2.0-or-later
"""Synthetic acceptance regression, including a late scan, an unobserved
swap, and device and mixer events. The test does not use the console."""
import struct,tempfile,hashlib
from grade import grade,Path
from summarize import headers
def check(folder,loss=False,miss=False,late=False,apufail=False,duplicate=False):
    path=folder/'synthetic.bin'
    a=dict.fromkeys(headers,0)
    n=150;hz=48000
    a.update(MAGIC=0x464d4f31,WATCH=1,W=1280,H=720,FPS1000=30000,HZ=hz,
             OPENMS=2000,RUNMS=2100,PLAYMS=2300,ENDMS=7300,CLOSEMS=7400,
             KIB0=61440,KIBMIN=13000,KIB1=60440,IDLE0=0,IDLE1=2100000,
             DECODED=n,RENDERED=n,SAMPLES=hz*5,FINISHED=1,DRAWS=n,ABI=36,
             FRAME0=1000,FRAME1=1300,APUHZ=hz,CHUNK=1024,REQUEST=hz*4,
             MIXRATE=hz,MISSING=1024 if miss else 0,AUDIO1=1 if apufail else 0,
             POST=7000)
    with path.open('wb') as f:
        f.write(struct.pack('<64I',*[a[k] for k in headers]))
        for i in range(n):
            pts=round((i-int(duplicate and i==80))*1000000/30)
            shown=1002+2*i
            if late and 75<=i<79:shown+=79-i
            f.write(struct.pack('<9I',pts,2300+round(i*1000/30),round(i*14),
                                pts,1000+2*i,i+1,0 if loss and i==70 else shown,
                                2200,25))
    sha=hashlib.sha256(path.read_bytes()).hexdigest()
    m=dict(media='fixture',expected=n,trace_sha256=sha,completion=[[8,dict(state='idle')]],
           code='LB3',label='synthetic',xbe='synthetic',ack_s=.05)
    film=dict(filename='B-Q3.mp4',sha256='fixture',frames=n,fps=30,peak_start_seconds=1.1)
    gradeA=grade(m,film,path)[0]
    m['trace_sha256']='wrong'
    try:grade(m,film,path)
    except ValueError as e:assert 'stale' in str(e)
    else:raise AssertionError('stale file accepted')
    return gradeA['failures']
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    assert check(p)=='none'
    for name,reason in [('loss','pictures'),('duplicate','pictures'),('late','holds'),('apufail','device'),('miss','mixer')]:
        assert reason in check(p,**{name:True}),name
print('PASS complete, missing receipt, repeated timestamp, timing, device, mixer and stale trace')
