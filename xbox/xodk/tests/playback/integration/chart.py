#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Screen uninstrumented HDMI recordings of the 20 s and 60 s Xbox chart controls."""
import argparse
import csv
import hashlib
from pathlib import Path
import statistics
import sys

import av
import numpy as np

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "labels")]
from pictures import analyze
from pairdigits import packet_times, require


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def screen(spec, source, clip):
    require(source.stem == spec, "wrong reference")
    count = 24 * int(spec[3:])
    with av.open(source) as donor:
        v = donor.streams.video[0]
        require(v.average_rate == 24 and (v.cctx.width, v.cctx.height) == (1280, 720), "wrong chart")
        require(sum(1 for _ in donor.decode(video=0)) == count, "unexpected source length")
    ts, lo, hi, gaps = packet_times(clip)
    require(.015 < lo and hi < .018 and not gaps, "capture timestamps")
    ids = analyze(clip, count, 60)
    require(0 <= ids[0][0] < ids[-1][0] < len(ts), "bad transition indices")
    require(all(a[1] < b[1] for a, b in zip(ids, ids[1:])), "unknown picture order")
    # Exclude the first onset. Last picture's final hold is not observed.
    pairs = list(zip(ids[1:], ids[2:]))
    durations = [1000*(ts[j]-ts[i]) for (i, _), (j, _) in pairs]
    holds = [j-i if b == a+1 else 0 for (i, a), (j, b) in pairs]
    start, end = ts[ids[1][0]], ts[ids[-1][0]]
    require(end-start > 10, "too short")
    phase = max(sum(h == 2 + ((a + p) % 2) for h, ((_, a), _) in zip(holds, pairs)) for p in (0, 1))
    # The test tone only supports an interior power screen. Its phase is ambiguous.
    power = []
    with av.open(clip) as camera:
        for frame in camera.decode(audio=0):
            t = float(frame.pts * frame.time_base)
            if start + .25 < t < end - .25:
                require(frame.format.name == "fltp", "expected planar float AAC")
                power.append(float(np.mean(np.square(frame.to_ndarray()))))
    require(power and statistics.median(power) > 1e-6, "no audible tone")
    threshold = statistics.median(power) * 10**(-24/10)
    return dict(chart=spec, source=digest(source), recording=digest(clip), visible=len(ids),
                first=ids[0][1], last=ids[-1][1], intervals=len(pairs),
                receiver_s=round(end-start, 5), speed=round((ids[-1][1]-ids[1][1])/24/(end-start), 6),
                changes_per_s=round(len(pairs)/(end-start), 4), two_or_three=sum(h in (2, 3) for h in holds),
                best_phase=phase, median_ms=round(statistics.median(durations), 3),
                p95_ms=round(float(np.percentile(durations, 95)), 3),
                p99_ms=round(float(np.percentile(durations, 99)), 3), worst_ms=round(max(durations), 3),
                audio_blocks=len(power), low_blocks=sum(p < threshold for p in power))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(args.source.stem in ("m2420", "b2420", "h2420", "h2460"), "unknown spec")
    result = screen(args.source.stem, args.source, args.capture)
    with args.out.open("x", newline="") as f:
        out = csv.DictWriter(f, fieldnames=list(result), lineterminator="\n")
        out.writeheader()
        out.writerow(result)
    print(result)
