# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare printed picture onsets with matched real soundtrack samples at the HDMI receiver."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'meter'))
from hdmi import decode
from pairdigits import packet_times

FS = 8000
SIZE = 4096
STEP = FS // 2
LABELS = 19037
RATE = 30
SEARCH = 2.0
EXCLUDE = int(.025 * FS)

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def lag(block, signal):
    """Zero-mean normalized correlation. Reject silence and competing matches."""
    n = len(block)
    if n != SIZE or len(signal) < n + 2 * EXCLUDE + 2:
        return
    y = block.astype(np.float64) - block.mean(dtype=np.float64)
    energy = y @ y
    if energy < 1.e-8 * n:
        return
    x = signal.astype(np.float64)
    # Valid correlation only. Circular terms start after the last complete block.
    size = 1 << (len(x) - 1).bit_length()
    cross = np.fft.irfft(np.fft.rfft(x, size) * np.conj(np.fft.rfft(y, size)), size)
    s, s2 = np.r_[0., np.cumsum(x)], np.r_[0., np.cumsum(x*x)]
    power = s2[n:] - s2[:-n] - (s[n:] - s[:-n])**2 / n
    corr = cross[:len(power)] / np.sqrt(energy * np.maximum(power, 1.e-8 * n))
    k = int(np.argmax(corr))
    rival = max(np.max(corr[:max(0, k-EXCLUDE)], initial=0.),
                np.max(corr[k+EXCLUDE+1:], initial=0.))
    if corr[k] >= .50 and corr[k] - rival >= .08 and 0 < k < len(corr)-1:
        return k, float(corr[k]), float(rival)

def match(ref, rt, pcm, ct, screens, ids):
    # Hold changes are evaluated at observed onsets, excluding the possibly cut first label.
    rows = []
    for i in range(0, len(ct)-SIZE+1, STEP):
        j = i + SIZE//2
        center = ct[j]
        index = int(np.searchsorted(screens, center))
        if index == 0 or index >= len(screens):
            continue
        k = index - (center-screens[index-1] < screens[index]-center)
        if k == 0 or abs(screens[k]-center) > .050:
            continue
        v = ids[k] / RATE
        a = v - (screens[k] - center)
        row = dict(t=round(float(center), 5), label=int(ids[k]), reason='',
                   correlation='', competitor='', lead_ms='', audio_offset_ms='')
        rows.append(row)
        if np.max(np.abs(np.diff(ct[i:i+SIZE]) - 1/FS)) > .015:
            row['reason'] = 'capture gap'
            continue
        lo, hi = np.searchsorted(rt, (a-SEARCH-SIZE/(2*FS), a+SEARCH+SIZE/(2*FS)))
        result = lag(pcm[i:i+SIZE], ref[lo:hi])
        if result is None:
            row['reason'] = 'unresolved'
            continue
        location, score, rival = result
        audio = rt[lo+location+SIZE//2]
        row.update(reason='matched', correlation=round(score, 4), competitor=round(rival, 4),
                   lead_ms=round(float((a-audio)*1000), 3),
                   audio_offset_ms=round(float((audio-center)*1000), 3))
    return rows

def describe(name, digest, rows):
    ok = [r for r in rows if r['reason']=='matched']
    if len(ok) < 3:
        raise ValueError('insufficient audio matches')
    def series(key):
        return np.array([r[key] for r in ok])
    lead, offset = series('lead_ms'), series('audio_offset_ms')
    pts = np.array([r['label']/RATE for r in ok])
    radius = min(10., (pts[-1]-pts[0]) / 4)
    a = np.median(offset[pts <= pts[0]+radius])
    b = np.median(offset[pts >= pts[-1]-radius])
    p5, med, p95 = np.percentile(lead, (5, 50, 95))
    return dict(capture=name, sha256=digest, windows=len(rows), matched=len(ok),
                capture_gap_windows=sum(r['reason']=='capture gap' for r in rows),
                first_source_s=round(float(pts[0]),3), last_source_s=round(float(pts[-1]),3),
                max_unmeasured_s=round(float(np.diff(pts).max()),3),
                audio_progress_change_ms=round(float(b-a),2),
                lead_p05_ms=round(float(p5),2), lead_median_ms=round(float(med),2),
                lead_p95_ms=round(float(p95),2))

def measure(base, source, times, path):
    digest = sha(path)
    meta = json.loads((base/(path.stem+'.json')).read_text())
    ts, _, _, _ = packet_times(path)
    with (base/(path.stem+'.csv')).open(newline='') as f:
        raw = list(csv.DictReader(f))
    if meta['digest'] != digest or len(raw)!=len(ts) or meta['saved_samples']!=len(ts):
        raise ValueError('stale labels')
    k = np.array([i for i,r in enumerate(raw) if int(r['accepted'])])
    if len(k)<2 or any(int(raw[i]['sample'])!=i for i in k):
        raise ValueError('invalid label sequence')
    ids = np.array([int(raw[i]['read']) for i in k])
    if ids.min()<0 or ids.max()>=LABELS or np.any(np.diff(ids)<0):
        raise ValueError('invalid picture ID')
    first = np.r_[True, np.diff(ids)!=0]
    pcm, clock = decode(path, 0, int(max(ts)+2), None)
    rows = match(source, times, pcm, clock, np.array(ts)[k[first]], ids[first])
    return describe(path.stem, digest, rows), rows

def write(path, rows):
    with path.open('x', newline='') as f:
        out = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n')
        out.writeheader()
        out.writerows(rows)

if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('reference', type=Path)
    p.add_argument('labels', type=Path)
    p.add_argument('captures', type=Path, nargs='+')
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--inputs', type=Path, default=Path(__file__).resolve().parent.parent/'vlc/inputs.csv')
    args = p.parse_args()
    with args.inputs.open() as f:
        donors = {r['sha256'] for r in csv.DictReader(f) if r['filename'].startswith('Big-Buck-Bunny-')}
    if sha(args.reference) not in donors:
        raise ValueError('unverified reference')
    args.out.mkdir(exist_ok=False)
    sound, timeline = decode(args.reference, 0, 636, None)
    reports = []
    for capture in args.captures:
        report, data = measure(args.labels, sound, timeline, capture)
        reports.append(report)
        write(args.out/(capture.stem+'.csv'), data)
        print(report['capture'], report['matched'], report['audio_progress_change_ms'],
              report['lead_median_ms'], flush=True)
    write(args.out/'clocks.csv', reports)
