# SPDX-License-Identifier: GPL-2.0-or-later
"""Cross-check the measured Q5 film and the clean tail without private inputs.

This checks consistency between recorded observations. It cannot remeasure
hardware or establish a digest from the absence of the actual recording.
"""
from pathlib import Path
import copy,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'movies'))
from audit import audit,rows

CONTROL='f9ca3be1df1d5ebd76a4e07a2deb63c38a078a3c721d601050f042eb35752bed'
MEASURED='dc2881a7d89bd60c1c87c6314ba557720fa250968eccd7492cab32d81318b69b'
CLEAN='81996438605d457d50dfbd0bb1b6e42f0ca9d32e837a3517c6dc171da6515458'
SOURCE='c46b2964e4aa3bb5121ec1db4d41d71f69fff7c674be06077eae40afa52e9b09'
TAIL='da39be070754617d896d2be810afd64c60a4242b882a943407561b958145312a'

def check(ok,reason):
    if not ok:
        raise ValueError(reason)

def index(items):
    by={r['capture']:r for r in items}
    check(len(by)==len(items),'duplicate capture')
    return by

def compare(data):
    m,=data['movies']
    check(audit(data['movies'],data['intervals'])==1,'film')
    orig,=[r for r in data['baseline'] if r['input']=='NB5']
    check(orig['source_sha256']==m['source_sha256']==SOURCE and
          orig['input']==m['input'] and orig['xbe']==CONTROL and m['xbe']==MEASURED,
          'wrong pairing')
    check(int(m['unique'])==19037 and m['failures']=='none' and
          float(m['phase_pct'])==100 and int(m['mix_missed'])==0 and
          int(orig['mix_missed'])==3072,'film counters')
    ref=index(data['clocks'])
    excerpts={r['recording']:r for r in data['excerpts']}
    views=index(data['hdmi'])
    check(len(views)==len(data['excerpts'])==3 and views.keys()==ref.keys()==excerpts.keys(),
          'different capture set')
    observed=0
    for name,v in views.items():
        r=ref[name]
        check(v['sha256']==r['sha256']==excerpts[name]['sha256']!=TAIL and
              v['trace']==m['trace'] and int(v['video_timing_valid'])==1,'stale control')
        n=int(v['complete_intervals'])
        check(n==int(v['receipt_agreement'])==int(v['last'])-int(v['first'])-1
              and v['holds']=='2x'+str(n),'incomplete measured holds')
        observed+=n
    check(observed==2247 and sum(int(r['matched']) for r in ref.values())==144,
          'measured coverage')
    v,=data['clean-hdmi']
    c,=data['clean-clocks']
    s,=data['clean-sound']
    launch,=data['clean-run']
    check(launch['source_sha256']==SOURCE and launch['xbe']==CLEAN and
          launch['result']=='idle' and launch['coverage']=='seek_tail' and
          not v['trace'] and not v['receipt_agreement'],'wrong clean evidence type')
    check(v['sha256']==c['sha256']==s['sha256']==launch['capture_sha256']==TAIL,
          'wrong tail digest')
    check(v['capture']==c['capture']==s['label']==launch['label'],'wrong tail label')
    count=int(v['last'])-int(v['first'])+1
    check(int(v['last'])==19036 and count==int(v['unique'])==3043 and
          int(v['complete_intervals'])==count-2 and v['holds']=='2x3041' and
          int(v['video_timing_valid'])==1 and not int(v['unreadable_inside']) and
          not int(v['unexpected_ids']),'incomplete clean timing')
    check(int(c['matched'])==int(c['windows'])==202 and not int(c['capture_gap_windows'])
          and not int(s['deep_mutes']) and int(s['injection_detected'])==1 and
          int(s['compared'])+int(s['quiet'])+int(s['outside_or_uncertain'])==int(s['windows']),
          'incomplete clean audio')
    return observed,count

if __name__=='__main__':
    data={key:rows(HERE/'full'/(key+'.csv')) for key in (
          'movies','intervals','hdmi','clocks','excerpts','clean-run','clean-hdmi',
          'clean-clocks','clean-sound')}
    data['baseline']=rows(HERE.parents[1]/'movies/movies.csv')
    observed,count=compare(data)
    for table,key,value in [('clean-run','coverage','whole_film'),('clean-hdmi','trace','x'),
                            ('movies','xbe',CLEAN),('hdmi','receipt_agreement','0'),
                            ('clean-clocks','matched','201'),('clean-sound','injection_detected','0'),
                            ('excerpts','sha256',TAIL)]:
        altered=copy.deepcopy(data)
        altered[table][0][key]=value
        try:
            compare(altered)
        except ValueError:
            continue
        raise ValueError('undetected mutation in '+table)
    print('PASS measured HDMI intervals',observed,'clean tail pictures',count,'negative controls 7')
