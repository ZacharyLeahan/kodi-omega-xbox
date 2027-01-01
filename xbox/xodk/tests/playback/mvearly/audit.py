# SPDX-License-Identifier: LGPL-2.1-or-later
"""Check candidate prefetch targets against pointers actually used for compensation."""
from trace import *
import csv
obj=Path(os.environ['MV_OBJS']).resolve(strict=True)
def audit_build(mode):
    codec=(obj/('mv-'+mode+'.c')).read_text()
    codec=codec.replace('#ifndef XBOX_MV_HINT','void mv_note(const uint8_t *);\n#define XBOX_MV_HINT(ptr) mv_note(ptr)\n#ifndef XBOX_MV_HINT')
    p=out/('audit-'+mode+'.c')
    p.write_text(codec)
    motion=(obj/'mv-off.c').read_text()
    i=motion.index('void ff_mpv_motion(')
    motion=motion[:i]+(here/'audit.inc').read_text()+'\n'+motion[i:]
    motion=motion.replace('    if (s->codec_id != AV_CODEC_ID_MPEG4)\n        prefetch_motion','    validate_mv(s,dir,ref_picture);\n    if (s->codec_id != AV_CODEC_ID_MPEG4)\n        prefetch_motion')
    m=out/'motion_audit.c'
    m.write_text(motion)
    flags=['-DAUDIT_SMART','-DAUDIT_ALL'] if mode=='allmb' else ['-DAUDIT_SMART'] if mode=='smart' else []
    host.link('audit-'+mode,p,[str(m),*flags])
def check(mode):
    with (out/('audit-'+mode+'.csv')).open('w',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(['window','mc','eligible','verified_hints'])
        rows={r['window']:r for r in csv.DictReader((out/'lines.csv').read_text().splitlines())}
        for c,start,end in windows:
            name=c+str(start)
            movie,=list(movies.glob(c+'*Q3.mp4'))
            x=sp.run([out/('audit-'+mode+'.exe'),movie,str(start*1000),str((end-start)*1000)],capture_output=True,text=True,cwd=out,creationflags=getattr(sp,'BELOW_NORMAL_PRIORITY_CLASS',0))
            if x.returncode:raise RuntimeError((name,mode,x.returncode,x.stderr))
            fields=x.stderr.strip().splitlines()[-1].split(',')
            assert fields[0]=='validated'
            mc,eligible,hints=map(int,fields[1:])
            row=rows[name]
            assert mc==int(row['calls']) and eligible==int(row['ok' if mode=='allmb' else 'coded'])
            if mode=='wave':assert hints==eligible*32
            if mode in ('allmb','smart'):assert hints==int(row[mode+'_hints'])
            print(mode,name,mc,eligible,hints,flush=True)
            writer.writerow([name,mc,eligible,hints])
            f.flush()
if __name__=='__main__':
    for mode in ('wave','smart','allmb'):
        if 'build' in sys.argv:audit_build(mode)
        check(mode)
