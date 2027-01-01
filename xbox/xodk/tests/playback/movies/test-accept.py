# SPDX-License-Identifier: GPL-2.0-or-later
"""Known-good, failed, incomplete, unmatched and identical-capture controls."""
from accept import check,compare,EXTERNAL,INTEGER,load
import json
from pathlib import Path
import tempfile

def main():
    good={**dict.fromkeys(INTEGER,0),**dict.fromkeys(EXTERNAL,True),
          'input':'LB3','source_sha256':'c'*64,'trace':'a'*64,'xbe':'b'*64,
          'clean_xbe':'d'*64,'timed_digest':'e'*64,'rig':'original-xbox-733',
          'ram_mib':128,'kernel':'regular','output':'720p60','codec':'mp4v-simple',
          'audio':'aac-48000-stereo','filter':'full','width':1280,'height':720,
          'expected':18000,'decoded':18000,'submitted':18000,'unique':18000,
          'shown':18000,'fps':30,'intervals':17999,'mix_checked':28000000,
          'measured_hz':60,'speed_x':1,'median_hold':33.33,'p95_hold':33.33,
          'p99_hold':33.33,'max_hold':33.33,'nominal_pct':100,'phase_pct':100,
          'cpu':75,'min_mib':22,'first_scan_est':536,'av_est_p95':36,
          'worst_abs_av_ms':37,'visible_seek_ms':840}
    assert check(good)['status']=='pass'
    trial=dict(good,trace='1'*64,xbe='2'*64,clean_xbe='3'*64,timed_digest='4'*64)
    assert compare(good,trial)['status']=='pass'
    assert compare(good,good)['status']=='unverified'
    assert compare(None,trial)['status']=='unverified'
    for k,value in [('cpu','nan'),('first_scan_est','inf'),('source_sha256',''),
                     ('av_calibrated',None),('mix_checked',-1),('apu',''),('nominal_pct','')]:
        assert check({**trial,k:value})['status']=='unverified',k
    for k,value in [('ram_mib',64),('input','NB3'),('filter','fast'),('audio','silent'),
                    ('output','480p'),('source_sha256','5'*64)]:
        r=compare(good,{**trial,k:value})
        assert r['status']=='unverified' and not r['regressions'],k
    for k,value in [('unique',17999),('mix_missed',1),('apu',1),('speed_x',.998),
                    ('worst_abs_av_ms',51),('visible_seek_ms',1000),('complete',False),
                    ('full_source_size',False),('reopened',False),('no_deliberate_skip',False)]:
        r=compare(good,{**trial,k:value})
        assert r['status']=='fail' and k in r['regressions'],k
    r=compare(good,dict(trial,p99_hold=50,max_hold=50))
    assert r['status']=='unverified' and r['review']==['p99_hold','max_hold']
    assert check(dict(trial,visible_seek_ms=1500,input='NB3'))['status']=='pass'
    assert compare(dict(good,complete=None),trial)['status']=='unverified'
    with tempfile.TemporaryDirectory() as name:
        p=Path(name)
        (p/'movies.csv').write_text('input,trace,cpu\nLB3,aaa,72\n')
        (p/'observations.json').write_text(json.dumps({'aaa':{'cpu':66}}))
        try:
            load(p)
        except ValueError:
            pass
        else:
            raise AssertionError('supplementary field overwrote a receipt')
    print('PASS matched, regressed, incomplete, unmatched, stale, review and tamper cases')

if __name__=='__main__':
    main()
