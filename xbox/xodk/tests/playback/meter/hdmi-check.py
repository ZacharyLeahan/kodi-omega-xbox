# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise the capture timebase without a recorder or audio device."""
import hdmi
from unittest.mock import patch
from types import SimpleNamespace
np = hdmi.np

def blocks(pcm, times):
    err = '\n'.join(
        f'n:{i} pts:{p} pts_time:{p/8000:.7f} fmt:flt rate:8000 nb_samples:400'
        for i,p in enumerate(times))
    return SimpleNamespace(stderr=err.encode(), stdout=pcm.astype('<f4').tobytes())

def test(gap):
    ref = np.random.default_rng(2690).standard_normal(240000)
    reference = blocks(ref, range(0,len(ref),400))
    offset = 3*8000
    times = [400*i+(gap if i>=82 else 0) for i in range(220)]
    observed = blocks(np.concatenate([ref[offset+p:offset+p+400] for p in times]),times)
    with patch.object(hdmi.subprocess,'run',side_effect=[reference,observed]):
        windows,gaps=hdmi.audio('ref','recording',0)
    assert len(windows)>12
    assert gaps==([gap/8] if gap else [])
    assert windows[0][0]<4 and windows[-1][0]>9
    assert max(abs(w[1]-3.) for w in windows)<1e-6
    if gap:
        assert not any(4.1-.512<t<4.1+gap/8000+.512 for t,*_ in windows)

for gap in [0, 1824, 1840, 1728]:
    test(gap)
print('PASS contiguous input and three timestamp gaps')
