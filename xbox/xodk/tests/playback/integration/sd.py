#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Count the 600 numbered SD source pictures on the recorded HD and SD displays."""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import sys
import av
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "labels"))
from digits import decode, digest, H, W


def measure(path, model):
    with av.open(path) as stream:
        video = stream.streams.video[0]
        size = (video.cctx.width, video.cctx.height)
        times = sorted(float(pkt.pts * pkt.time_base) for pkt in stream.demux(video) if pkt.size)
    with av.open(path) as stream:
        audio = [(float(a.pts * a.time_base), a.samples / a.sample_rate,
                  float(np.mean(np.square(a.to_ndarray().astype(float))))) for a in stream.decode(audio=0)]
    # These are the observed screen geometries for the one prepared SD file.
    # Rescale only the spatial region. The timestamps come from the original.
    scale = {(720, 404): "scale=1280:720,", (1280, 720): "",
             (720, 480): "crop=720:360:0:60,scale=1280:720,"}[size]
    vf = scale + "crop=624:26:328:434,scale=312:13:flags=area,format=gray"
    raw = subprocess.check_output([os.getenv("FFMPEG", "ffmpeg"), "-v", "error", "-nostdin",
                                   "-i", path, "-filter_threads", "1", "-vf", vf,
                                   "-fps_mode", "passthrough", "-an", "-f", "rawvideo", "-"])
    frames = np.frombuffer(raw, dtype=np.uint8).reshape((-1, H, W))
    if len(times) != len(frames):
        raise ValueError("receiver timestamp and read count disagree")
    labels, scores, margins, ok = decode(frames, model)
    hits = np.flatnonzero(ok)
    if not len(hits):
        raise ValueError("no readable labels")
    starts = hits[np.r_[True, np.diff(labels[ok]) != 0]]
    periods = np.diff(times)
    holds = np.diff(np.array(times)[starts[1:]])
    return dict(sha256=digest(path), width=size[0], height=size[1], samples=len(times),
                unique=len(set(labels[ok])), first=labels[hits[0]], last=labels[hits[-1]],
                consecutive=int(np.array_equal(labels[starts], np.arange(2100, 2700))),
                unresolved=hits[-1]+1-hits[0]-len(hits), min_margin=round(float(min(margins[ok])), 4),
                sample_gap_max_ms=round(max(periods)*1000, 3), intervals=len(holds),
                ideal=int(np.count_nonzero(np.abs(holds-1/30) < .002)),
                active_audio_blocks=sum(p > 1e-4 for _, _, p in audio),
                audio_gaps=sum(abs(a[0]+a[1]-b[0]) > .015 for a, b in zip(audio, audio[1:])))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("glyphs", type=Path)
    cli.add_argument("source", type=Path)
    cli.add_argument("captures", nargs="+", type=Path)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    glyphs = dict(np.load(args.glyphs, allow_pickle=False))
    reference = measure(args.source, glyphs)
    if not reference["consecutive"] or reference["unresolved"]:
        raise ValueError("expected numbered 720x404 source with IDs 2100 to 2699")
    rows = [reference] + [measure(file, glyphs) for file in args.captures]
    with args.out.open("x", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(reference), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
