# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise known sound alignment, timestamp gaps, silence and repeated matches."""
import numpy as np
from clockmatch import FS, SIZE, lag, match, describe

def run():
    rng = np.random.default_rng(17)
    noise = rng.normal(0, .1, FS*18)
    t = np.arange(len(noise))/FS
    assert lag(noise[:SIZE], noise[:SIZE]) is None
    assert lag(noise[:SIZE]*0, noise) is None
    assert lag(noise[:SIZE], noise*0) is None
    assert lag(noise[:SIZE], np.tile(noise[:SIZE], 4)) is None
    assert lag(.7*noise[:SIZE]+.02, noise[:SIZE*3]) is None  # boundary peak
    # Check the FFT implementation against the directly evaluated normalized correlation.
    for k in (1, 7, 197, 330, FS*3-1):
        target = .32*noise[k:k+SIZE]-.03+rng.normal(0,.002,SIZE)
        pos, corr, _ = lag(target,noise[:FS*3+SIZE])
        assert pos==k
        assert abs(corr-np.corrcoef(target,noise[k:k+SIZE])[0,1]) < 1.e-10
    ts = np.arange(300)/30
    ids = np.arange(300)+60
    for ms in (73.5, -23.25, 0, 1200, -1200):
        k = FS*2-round(ms*FS/1000)
        pcm = .5*noise[k:k+FS*10]+.03
        rows = match(noise, t, pcm, t[:len(pcm)], ts, ids)
        assert len(rows)==19 and all(r['lead_ms']==ms for r in rows)
        report = describe('synthetic', '-', rows)
        assert report['lead_median_ms']==ms and not report['audio_progress_change_ms']
    gap = t[:len(pcm)].copy()
    gap[FS*5:] += .230
    rows = match(noise, t, pcm, gap, ts, ids)
    assert any(r['reason']=='capture gap' for r in rows)
    assert describe('synthetic','-',rows)['audio_progress_change_ms']==-230
    advance = np.repeat(np.arange(20), FS//2)
    # Drift of 1 ms per 500 ms window, leaving a nearly complete block intact.
    pcm = noise[FS*2+np.arange(FS*10)-advance*8]
    rows = match(noise, t, pcm, t[:len(pcm)], ts, ids)
    assert [r['lead_ms'] for r in rows] == list(range(19))
    print('PASS signed delay, drift, gain, silence, boundary, repeated match and capture gap')

if __name__=='__main__':
    run()
