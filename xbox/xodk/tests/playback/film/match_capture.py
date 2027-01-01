#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Match an unmarked, constant-rate film to a 1280x720p60 HDMI capture.

Requires FFmpeg and NumPy. For letterboxed, square-pixel 2:1 or scope video
filling the 1280-wide display. Scores estimate identity, never certify scanout.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import subprocess

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np


def signatures(ffmpeg, path, crop=""):
    command = [
        ffmpeg, "-v", "error", "-nostdin", "-threads", "3", "-filter_threads", "1",
        "-i", path, "-an", "-vf", crop + "scale=160:80:flags=area,format=gray",
        "-fps_mode", "passthrough", "-f", "rawvideo", "-",
    ]
    raw = subprocess.check_output(command)
    a = np.frombuffer(raw, np.uint8).reshape(-1, 80, 160)[:, 2:78, 3:-3]
    a = a.reshape(len(a), -1).astype("f")
    a -= a.mean(axis=1, keepdims=True)
    a /= np.maximum(2, a.std(axis=1, keepdims=True))
    return a


def compare(source, camera, index, predicted, wide=False):
    # Fit the unknown capture start and allow small local drift. Probe only
    # a subset of pixels, limiting influence of cuts and unmatched footage.
    def best(rows, center, margin):
        shifts = np.arange(int(center) - margin, int(center) + margin)
        reference = source[index[rows], ::19]
        costs = []
        for shift in shifts:
            i = np.rint(predicted[rows] + shift).astype(int).clip(0, len(camera)-1)
            delta = np.mean(np.abs(reference - camera[i, ::19]), axis=1)
            costs.append(np.minimum(delta, .22).mean())
        return shifts[np.argmin(costs)]

    if wide:
        offset = best(np.arange(12, len(index)-5, 13), 0, 420)
    else:
        offset = best(np.arange(12, len(index)-5, 9), 155, 138)
    starts = np.arange(0, len(index), 120)
    local = [best(np.arange(i, min(i+120, len(index)), 2), offset, 15)
             for i in starts]
    expected = predicted + np.interp(np.arange(len(index)), starts+60, local)
    sample = np.arange(len(camera))
    sample = sample[(sample >= expected[0]-3) & (sample <= expected[-1]+4)]
    guess = index[(np.searchsorted(expected, sample)-1).clip(0, len(index)-1)]
    candidates = (guess[:, None] + np.arange(-5, 6)).clip(0, len(source)-1)
    dist = np.empty(candidates.shape)
    for start in range(0, len(sample), 48):
        block = slice(start, start+48)
        ref = camera[sample[block]]
        for k in range(candidates.shape[1]):
            diff = ref - source[candidates[block, k]]
            dist[block, k] = np.square(diff).mean(axis=1)
    order = dist.argsort(axis=1)
    j = np.arange(len(sample))
    error = dist[j, order[:, 0]]
    frame = candidates[j, order[:, 0]]
    margin = (dist[j, order[:, 1]] - error) / (error + .00001)
    # A looser error bound with stronger separation accommodates startup OSD.
    valid = (((error < .10) & (margin > .02)) |
             ((error < .23) & (margin > .15))) & (abs(frame - guess) < 5)
    summary = dict(capture_samples=len(camera), source_frames=len(source),
                   offset=int(offset), accepted_samples=int(valid.sum()),
                   distinct_candidates=len(np.unique(frame[valid])),
                   strong_candidates=len(np.unique(frame[valid & (margin > .10)])))
    return summary, np.c_[sample, frame, guess, error, margin, valid]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("capture", type=Path)
    parser.add_argument("events", type=Path, help="ticks.csv from the comparison")
    parser.add_argument("label")
    parser.add_argument("active_height", type=int, choices=(536, 640))
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--wide", action="store_true", help="also fit delayed capture starts")
    args = parser.parse_args()
    with args.events.open(newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["label"] == args.label]
    if len(rows) < 30:
        parser.error("need at least 30 timed presentation events")
    index = np.array([int(r["source_frame"]) for r in rows])
    time = np.array([int(r["at_ms"]) for r in rows]) * .06
    source = signatures(args.ffmpeg, args.source)
    if index.min() < 0 or index.max() >= len(source):
        parser.error("input and events differ in length")
    h = args.active_height
    camera = signatures(args.ffmpeg, args.capture, f"crop=1280:{h}:0:{(720-h)//2},")
    summary, _ = compare(source, camera, index, time, args.wide)
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
