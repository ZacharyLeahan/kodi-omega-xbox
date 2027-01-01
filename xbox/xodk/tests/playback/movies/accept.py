# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare receipts for the same movie and route. Missing evidence never passes."""
import argparse
import json
import math
import re
from pathlib import Path
from audit import rows

IDENTITY = ('rig', 'ram_mib', 'kernel', 'output', 'codec', 'audio', 'filter', 'source_sha256',
            'input', 'width', 'height', 'fps', 'expected')
SOURCES = ('source_sha256', 'xbe', 'trace')
INTEGER = ('expected', 'decoded', 'submitted', 'shown', 'unique', 'missing', 'reverse',
           'delivery_errors', 'mix_checked', 'mix_short', 'mix_errors', 'mix_missed',
           'apu', 'apu_drop', 'overflow', 'cadence_errors', 'holds_ge100', 'intervals')
VALUE = ('speed_x', 'nominal_pct', 'phase_pct', 'median_hold', 'p95_hold', 'p99_hold',
         'max_hold', 'cpu', 'min_mib', 'first_scan_est', 'av_est_p95', 'measured_hz')
# These are independent observations. Never infer them from a play request,
# an audio device counter, a trace checksum, or an uncalibrated video match.
EXTERNAL = ('clean_xbe','timed_digest','ordinary_release','physical','profiler_off',
            'continuous_polling_off','complete','reopened','baseline_memory_recovered',
            'visible_seek_ms','seek_correct','audio_continuous','av_calibrated',
            'worst_abs_av_ms','no_deliberate_skip','full_source_size','picture_checked','feature_soak','dashboard_returned',
            'pause_resume','bidirectional_seek','stop_reliable','ordinary_timing_passed')

def positive(value):
    return value is True or value in ('yes','true')

def number(value):
    try:
        if isinstance(value, bool):
            return None
        f=float(value)
        return f if math.isfinite(f) and f>=0 else None
    except (ValueError,TypeError,OverflowError):
        return None

def digest(s):
    return bool(re.fullmatch('[a-fA-F0-9]{64}',str(s)))

def check(m):
    bad,unknown,warn=[],[],[]
    val={k:number(m.get(k)) for k in INTEGER+VALUE}
    for name in IDENTITY:
        if not str(m.get(name) or '').strip():
            unknown.append(name)
    for k in ('width','height','ram_mib','fps'):
        if not number(m.get(k)):
            unknown.append(k)
    if m.get('kernel') and m.get('kernel')!='regular':
        unknown.append('regular_kernel_required')
    if number(m.get('fps')) not in (24,30):
        unknown.append('unsupported_cadence')
    for k in SOURCES:
        if not digest(m.get(k)):
            unknown.append(k)
    for k,v in val.items():
        if v is None or (k in INTEGER and not v.is_integer()):
            unknown.append(k)
            val[k]=None
    def test(k,p,fail=True):
        if val[k] is not None and not p(val[k]):
            (bad if fail else warn).append(k)
    test('expected',lambda n:n>1)
    for k in ('mix_checked','min_mib','first_scan_est'):
        test(k,lambda v:v>0)
    for k in ('missing','reverse','delivery_errors','mix_short','mix_errors','mix_missed',
              'apu','apu_drop','overflow','cadence_errors','holds_ge100'):
        test(k,lambda n:n==0)
    if val['expected'] is not None:
        for k in ('decoded','submitted','shown','unique'):
            test(k,lambda n:n==val['expected'])
        test('intervals',lambda n:n==val['expected']-1)
    for k in ('nominal_pct','phase_pct','cpu'):
        test(k,lambda n:n<=100)
    test('cpu',lambda n:n<=90,False)
    test('nominal_pct',lambda n:n>=95)
    test('speed_x',lambda n:.999<=n<=1.001)
    test('max_hold',lambda n:n<100)
    test('av_est_p95',lambda n:n<=60)
    test('measured_hz',lambda n:59.8<n<60.2)
    for k in ('median_hold','p95_hold','p99_hold'):
        test(k,lambda n:n>0)
    for first,second in zip(('median_hold','p95_hold','p99_hold'),('p95_hold','p99_hold','max_hold')):
        if val[first] is not None and val[second] is not None and val[first]>val[second]:
            bad.append('hold_order')
    if m.get('warn_empty') in ('true','True',True):
        warn.append('empty_queue')
    for k in EXTERNAL:
        v=m.get(k)
        if k in ('clean_xbe','timed_digest'):
            if not digest(v):
                unknown.append(k)
            elif k=='clean_xbe' and v==m.get('xbe'):
                unknown.append('clean_and_diagnostic_same_image')
        elif k in ('visible_seek_ms','worst_abs_av_ms'):
            x=number(v)
            if x is None:
                unknown.append(k)
            elif k=='visible_seek_ms':
                if str(m.get('input','')).startswith('L') and x>=1000:
                    bad.append(k)
            elif x>50:
                bad.append(k)
        elif not positive(v):
            if v is False or v in ('no','false'):
                bad.append(k)
            else:
                unknown.append(k)
    return dict(status='fail' if bad else 'unverified' if unknown else 'pass',
                failures=sorted(set(bad)),unverified=sorted(set(unknown)),warnings=warn)

def compare(control,trial):
    result=check(trial)
    result.update(regressions=[],review=[])
    def unmatched(reason):
        result['unverified'].append(reason)
        if result['status']=='pass':
            result['status']='unverified'
        return result
    if control is None:
        return unmatched('missing_control')
    mismatch=[k for k in IDENTITY if not control.get(k) or str(control[k])!=str(trial.get(k))]
    if mismatch:
        return unmatched('unmatched_'+','.join(mismatch))
    if trial.get('trace')==control.get('trace') or (trial.get('timed_digest') and trial.get('timed_digest')==control.get('timed_digest')):
        return unmatched('reused_observation')
    report=check(control)
    result['control_status']=report['status']
    if report['status']!='pass':
        unmatched('unqualified_control')
    result['regressions']=sorted(set(result['failures'])-set(report['failures']))
    # One refresh at 60 Hz is meaningful. A single pass still needs a repeat.
    for k,limit in (('p95_hold',16.6),('p99_hold',16.6),('max_hold',16.6),
                    ('cpu',3),('first_scan_est',250),('min_mib',-2),('nominal_pct',-1)):
        before,after=number(control.get(k)),number(trial.get(k))
        if before is None or after is None:
            continue
        if (after-before)/limit>=1:
            result['review'].append(k)
    if result['review'] and result['status']=='pass':
        unmatched('repeat_regression_check')
    return result

def load(folder):
    # Supplemental observations must refer to an exact trace, never just a label.
    profiles=folder/'observations.json'
    extra=json.loads(profiles.read_text(encoding='utf-8')) if profiles.is_file() else {}
    found={}
    for row in rows(folder/'movies.csv'):
        key=row['input']
        if key in found:
            raise ValueError(f'duplicate route {key}')
        more=extra.get(row['trace'],{})
        if not set(more).issubset(set(IDENTITY+EXTERNAL)-set(row)):
            raise ValueError('observations may not overwrite receipt fields')
        found[key]={**row,**more}
    return found

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('trial',type=Path)
    p.add_argument('--control',type=Path)
    args=p.parse_args()
    trial=load(args.trial)
    base=load(args.control) if args.control else {}
    output={key:compare(base.get(key),record) if args.control else check(record)
            for key,record in trial.items()}
    for key in base.keys()-trial.keys():
        output[key]=dict(status='unverified',unverified=['missing_trial'])
    if not output:
        raise ValueError('no observations')
    print(json.dumps(output,sort_keys=True,indent=2))
    raise SystemExit(1 if any(r['status']=='fail' for r in output.values()) else
                     2 if any(r['status']=='unverified' for r in output.values()) else 0)
