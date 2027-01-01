# SPDX-License-Identifier: GPL-2.0-or-later
"""Standalone consistency checks. No Xbox, SDK, network or media required."""
import csv
import json
from pathlib import Path
import struct
import tempfile
from score import read, compare

HERE=Path(__file__).resolve().parent


def csvfile(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def archive():
    rows=csvfile(HERE/'results.csv')
    cases={(r['fixture'],int(r['fast']),int(r['mode'])):r for r in rows}
    assert len(rows)==len(cases)==72
    assert sum(int(r['frames']) for r in rows)==3480*6
    for name in ('bunny24','h2420','b2420','slices','plain','temporal'):
        for fast in (0,1):
            variants=[cases[name,fast,mask] for mask in range(6)]
            for key in ('file_sha256','yuv_sha256'):
                assert len({r[key] for r in variants})==1 and len(bytes.fromhex(variants[0][key]))==32
            for mask,r in enumerate(variants):
                assert int(r['selected'])==mask and int(r['geometry'])==1
                assert int(r['list0'])+int(r['list1'])==int(r['usable'])
                assert int(r['usable'])+int(r['edges'])<=int(r['lists'])
                assert (int(r['hints'])>0)==(mask>=2)
                assert (int(r['omitted'])>0)==(mask==4)
                if name=='b2420':assert int(r['list1'])==0
            all_yuv,filtered=variants[3:5]
            assert int(all_yuv['hints'])==int(filtered['hints'])+int(filtered['omitted'])
            for key in ('calls','lists','list0','list1','usable','edges','crossing'):
                assert all_yuv[key]==filtered[key]
        assert cases[name,1,0]['file_sha256']==cases[name,0,0]['file_sha256']
    guards=csvfile(HERE/'guarded.csv')
    assert len(guards)==8 and all(int(r['calls'])>0 and r['usable']==r['hints']=='0' for r in guards)
    model=csvfile(HERE/'footprint.csv')
    assert len(model)==18
    for name in ('bunny24','h2420','b2420'):
        group=[r for r in model if r['source']==name]
        assert {int(r['mask']) for r in group}==set(range(6))
        for key in ('read_requests','write_requests','dest_requests','yuv_sha256'):
            assert len({r[key] for r in group})==1
        for r in group:
            for kind in ('early','old','read','dest','write'):
                assert int(r[kind+'_requests'])>=int(r[kind+'_cold'])>=int(r[kind+'_used'])
    code=csvfile(HERE/'code.csv')
    assert len(code)==6 and code[0]['text_sha256']=='f3762ddec2569ae021692f4098eae59357aa14cf962bf2717180af7bf1415fab'
    for row in code:
        assert int(row['text_bytes'])>0
        assert len(bytes.fromhex(row['text_sha256']))==len(bytes.fromhex(row['object_sha256']))==32


def parser():
    # Artificial data only. No performance data is inferred from it.
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/'parser.json'
        order='012345543210'
        data=bytearray(struct.pack('<4I',3*len(order),0,0,0))
        rows=[]
        for key in order:
            row=dict(mask=int(key),selected=int(key),wall=30,decoded=2,packets=2,bytes=5,ticks=30,
                     idle=0,free=5000,done=1,sig=0x31415926,refs=2,fallback=0,mode=48)
            row.update({f'h{k}':k+1 for k in range(8)})
            rows.append(row)
            for n,record in enumerate(((1,2,-1,0),(2,3,1,1),(-1,0,2,3))):
                data+=struct.pack('<4i4I',*record,n*10,n*10+10,7333333,n)
        p.with_suffix('.bin').write_bytes(data)
        meta=dict(source='Y72024fast',order=order,checked=0,rows=rows)
        p.write_text(json.dumps(meta))
        phases=list(compare(read(p,False)))
        assert len(phases)==18 and all(r['repetitions']==2 and r['throughput_gain_pct']==0 for r in phases)
        for name in ('h5','sig','decoded','refs','fallback','selected','mode'):
            rows[2][name]+=1
            p.write_text(json.dumps(meta))
            try:read(p,False)
            except ValueError: pass
            else:raise AssertionError('Accepted wrong '+name)
            rows[2][name]-=1


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions are required')
    archive()
    parser()
    print('Host archive, footprint and parser checks passed')
