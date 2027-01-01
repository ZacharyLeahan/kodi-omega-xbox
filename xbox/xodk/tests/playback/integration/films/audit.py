# SPDX-License-Identifier: GPL-2.0-or-later
"""Match unnumbered 24 Hz films and their actual AAC sound to a local 720p60 capture.
Sound matching and mute screen adapted from Omega xodk/tests/playback/labels/{clockmatch,continuity}.py.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[name] = "1"
if os.name == "nt":
    import ctypes
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)
import av
import numpy as np

FILMS = {
    "S4": ("Sintel-1280x546-24-Q4.mp4", 546, 21312, "8797e8f272fde517dcf1616d3a11c89cd01c27162c943ea12fcfb82c314ec3bc"),
    "T3": ("Tears-of-Steel-1280x572-24-Q3.mp4", 572, 17616, "144324f0a6995301fd810bcc8674b168870493d414807a3c60afc6966dbe9cd6"),
    "S3": ("Sintel-1280x546-24-Q3.mp4", 546, 21312, "9905427b56c50fe43160ebbd9612e643fde41b87c40676d92fbf490622b80111"),
}
FS, N, HOP = 8000, 4096, 4000


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def frames(path, kind, lo=0, hi=np.inf):
    with av.open(str(path), format="mov", options={"protocol_whitelist": "file"}) as container:
        stream = getattr(container.streams, kind)[0]
        stream.codec_context.thread_count = 1
        if lo > 0:
            container.seek(round(lo * av.time_base))
        for f in container.decode(stream):
            if f.pts is None:
                raise ValueError("missing presentation timestamp")
            if f.time > hi:
                break
            yield f


def sound(path, lo=0, hi=np.inf):
    resample = av.AudioResampler(format="flt", layout="mono", rate=FS)
    pcm, starts = [], []
    for frame in frames(path, "audio", lo, hi):
        for f in resample.resample(frame):
            starts.append(round(f.time * FS))
            pcm.append(f.to_ndarray()[0])
    lengths = np.array([len(y) for y in pcm])
    indices = np.arange(lengths.sum())
    clock = (indices + np.repeat(starts - (lengths.cumsum() - lengths), lengths)) / FS
    # Receiver block timestamps can jitter by a millisecond or two. Retain
    # each sample's original timestamp. Never binary-search the receiver clock.
    if len(clock) < 3 * FS or np.any(np.diff(clock) < -.004):
        raise ValueError("short sound or large backwards timestamp")
    return np.concatenate(pcm), clock


def lag(y, x):
    if len(x) < N + 3:
        return
    y = y.astype(float) - y.mean(dtype=float)
    power = y @ y
    if power < 1e-8 * N:
        return
    x = x.astype(float)
    length = 1 << (len(x) - 1).bit_length()
    cross = np.fft.irfft(np.fft.rfft(x, length) * np.conj(np.fft.rfft(y, length)), length)
    s, q = np.r_[0., x.cumsum()], np.r_[0., (x*x).cumsum()]
    den = q[N:] - q[:-N] - (s[N:] - s[:-N])**2 / N
    corr = cross[:len(den)] / np.sqrt(power * np.maximum(den, 1e-8 * N))
    k = int(corr.argmax())
    rival = max(corr[:max(0, k-200)].max(initial=0.), corr[k+201:].max(initial=0.))
    if corr[k] >= .50 and corr[k] - rival >= .08 and 0 < k < len(corr)-1:
        return k, float(corr[k]), float(rival)


def clockmatch(ref, rt, pcm, ct, hint):
    rows, hits = [], []
    for i in range(0, len(pcm)-N+1, HOP):
        center = ct[i + N//2]
        row = dict(receiver_s=round(float(center), 6), source_s="", offset_ms="", score="",
                   rival="", reason="ambiguous")
        rows.append(row)
        if np.max(np.diff(ct[i:i+N])) > .015:
            row["reason"] = "capture gap"
            continue
        mode = hits and center - hits[-1][0] < 2
        expect = center + (hits[-1][1] if hits else hint)
        radius = 2 if mode else 10
        left, right = np.searchsorted(rt, (expect-radius-.256, expect+radius+.256))
        match = lag(pcm[i:i+N], ref[left:right])
        if match is None:
            continue
        k, score, rival = match
        source = rt[left+k+N//2]
        hits.append((center, source-center))
        row.update(source_s=round(float(source), 6), offset_ms=round(float(source-center)*1000, 3),
                   score=round(score, 5), rival=round(rival, 5), reason="matched")
    if len(hits) < 5:
        raise ValueError("too few unique sound matches, check --offset and source")
    return rows, np.array(hits).T


def bracket(clock, t):
    centers, lag_s = clock
    i = np.searchsorted(centers, t)
    k = i.clip(1, len(centers)-1)
    valid = ((i > 0) & (i < len(centers)) & (centers[k]-centers[k-1] < 1.01)
             & (np.abs(lag_s[k]-lag_s[k-1]) <= .00301))
    return t + np.interp(t, centers, lag_s), valid


def mute_screen(ref, rt, pcm, ct, clock):
    def energy(samples):
        return np.r_[0., np.cumsum(samples * samples, dtype=float)]

    def power(e, i):
        return np.maximum((e[i+128]-e[i])/128, 1e-16)

    pos = np.arange(0, len(pcm)-128, 32)
    src, usable = bracket(clock, ct[pos])
    idx = np.searchsorted(rt, src)
    usable &= (idx >= 16) & (idx + 144 < len(ref)) & (ct[pos+127]-ct[pos] < .017)
    i, j = pos[usable], idx[usable]
    expected = energy(ref)
    floor = np.minimum.reduce([power(expected, j+k) for k in (-16, -8, 0, 8, 16)])
    active = floor >= 1e-4
    report = dict(active=int(active.sum()), quiet=int((~active).sum()), excluded=int((~usable).sum()),
                  deep_windows=None, deep_groups=None, gain_db=None, injected_detected=False)
    if active.sum() < 100:
        return report
    i, j, floor = i[active], j[active], floor[active]
    received = power(energy(pcm), i)
    gain = np.median(10*np.log10(received / power(expected, j)))
    if not -30 < gain < 12:
        return report
    level = 10*np.log10(received / floor) - gain
    bad = i[level < -24]
    clean = i[np.abs(level) < 2]
    if len(clean):
        n = clean[len(clean)//2]
        # Positive control in a throwaway sample window, with no output media.
        probe = pcm[n:n+192].copy()
        probe[:round(1024*FS/48000)] = 0
        report["injected_detected"] = bool(10*np.log10(power(energy(probe), 0) / floor[np.searchsorted(i, n)])-gain < -24)
    report.update(deep_windows=len(bad), deep_groups=int(bool(len(bad))) + int((np.diff(bad)>128).sum()),
                  gain_db=round(float(gain), 3), first_deep_s=round(float(ct[bad[0]]), 4) if len(bad) else None)
    return report


def signatures(path, height, capture=False, lo=0, hi=np.inf):
    # Exact center crop of luma, including odd letterbox offsets. Average 32 taps per cell.
    top = (720-height)//2 if capture else 0
    y = top + (np.arange(28)[:, None]*height//28 + np.arange(2, 17, 4)).reshape(-1)
    ts, features = [], []
    for f in frames(path, "video", lo, hi):
        if f.width != 1280 or f.height != (720 if capture else height) or f.format.name not in ("yuv420p", "yuvj420p", "nv12"):
            raise ValueError("expected 8-bit reference or 1280x720 HDMI receiver")
        plane = f.planes[0]
        luma = np.frombuffer(plane, "u1", count=f.height * plane.line_size).reshape(f.height, plane.line_size)
        cells = luma[y, 2:1280:4].reshape(28, 4, 40, 8)
        features.append(cells.mean((1, 3), dtype=np.float32).reshape(-1))
        ts.append(f.time)
    t, x = np.array(ts), np.stack(features)
    if np.any(np.diff(t) <= 0):
        raise ValueError("non-monotonic video PTS")
    x -= x.mean(1, keepdims=True)
    norm = np.linalg.norm(x, axis=1)
    x /= np.maximum(norm[:, None], 1)
    x[norm < 3*np.sqrt(x.shape[1])] = 0
    return t, x


def identify(rt, ref, ct, screen, clock):
    source, valid = bracket(clock, ct)
    labels = np.full(len(ct), -1, dtype=int)
    for lo in range(0, len(ct), 48):
        ix = np.flatnonzero(valid[lo:lo+48]) + lo
        if not len(ix):
            continue
        target = source[ix]
        a, b = np.searchsorted(rt, (target.min()-.31, target.max()+.31))
        if b-a < 3:
            continue
        # Neither score uses an expected cadence. Require two spatial subsets to agree.
        x, y = screen[ix], ref[a:b]
        odd = x[:, 1::2] @ y[:, 1::2].T
        even = x[:, ::2] @ y[:, ::2].T
        err = np.maximum(0., 1.-odd-even)
        err[np.abs(rt[None, a:b]-target[:, None]) > .30] = np.inf
        k = np.argmin(err, axis=1)
        best, rival = np.partition(err, 1, axis=1)[:, :2].T
        good = (best < .05) & np.isfinite(rival) & (rival > 1.35*best+.0002)
        # Each half of the normalized descriptor has its own energy.
        for shift, score in enumerate((even, odd)):
            sq = (y[:, shift::2]**2).sum(1)
            part = score - .5*sq
            part[~np.isfinite(err)] = -np.inf
            good &= part.argmax(1) == k
        labels[ix[good]] = np.rint(rt[a+k[good]]*24).astype(int)
    return labels, source, valid


def cadence(t, ids, source):
    real = ids >= 0
    adjacent = real[1:] & real[:-1] & (np.abs(np.diff(t)-1/60) <= .002)
    delta = np.diff(ids)
    start = np.flatnonzero(adjacent & (delta == 1)) + 1
    rows = []
    for i, j in zip(start, start[1:]):
        if ids[j] != ids[i]+1 or not np.all(adjacent[i:j]) or np.any(ids[i:j] != ids[i]):
            continue
        rows.append(dict(receiver_s=round(float(t[i]), 6), sample=int(i), source_index=int(ids[i]),
                         ticks=int(j-i), hold_ms=round(float(t[j]-t[i])*1000, 3),
                         apparent_lead_ms=round(float(ids[i]/24-source[i])*1000, 3)))
    holds = np.array([r["ticks"] for r in rows], int)
    linked = np.array([a["sample"]+a["ticks"] == b["sample"] for a, b in zip(rows, rows[1:])], bool)
    alternating = linked & (((holds[1:]==3) & (holds[:-1]==2)) | ((holds[1:]==2) & (holds[:-1]==3)))
    lead = [r["apparent_lead_ms"] for r in rows]
    return rows, dict(receiver_samples=len(t), accepted_samples=int(real.sum()),
                      distinct_candidates=len(np.unique(ids[real])), interior_holds=len(rows),
                      two=int((holds==2).sum()), three=int((holds==3).sum()),
                      other=int(((holds!=2) & (holds!=3)).sum()), adjacent_pairs=int(linked.sum()),
                      alternating=int(alternating.sum()), forward_jumps=int((adjacent & (delta>1)).sum()),
                      reversals=int((adjacent & (delta<0)).sum()), max_ticks=int(holds.max(initial=0)),
                      lead_ms_p05_p50_p95=np.percentile(lead, (5,50,95)).round(2).tolist() if lead else None)


def write(path, rows):
    if rows:
        with path.open("x", newline="", encoding="utf8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


def run(args):
    name, height, total, sha = FILMS[args.film]
    movie, cap = args.library / name, args.capture
    if args.out.exists():
        raise ValueError("use a fresh --out directory")
    if not movie.is_file() or not cap.is_file() or digest(movie) != sha:
        raise ValueError("missing local file or reference digest mismatch")
    before = cap.stat()
    pcm, ct = sound(cap)
    ref, rt = sound(movie, args.offset-12, args.offset+ct[-1]+12)
    if np.any(np.diff(rt) <= 0) or np.max(np.diff(rt)) > .001:
        raise ValueError("discontinuous reference audio")
    matches, clock = clockmatch(ref, rt, pcm, ct, args.offset)
    mute = mute_screen(ref, rt, pcm, ct, clock)
    times, offset = clock
    matched = times + offset
    vt, screen = signatures(cap, height, True)
    if not .015 < np.median(np.diff(vt)) < .018:
        raise ValueError("expected 60 Hz passthrough timestamps")
    st, video = signatures(movie, height, False, matched.min()-2, matched.max()+2)
    if np.any(np.abs(np.diff(st)-1/24) > .00001):
        raise ValueError("reference timing is not contiguous 24 fps")
    ids, source, valid = identify(st, video, vt, screen, clock)
    rows, visual = cadence(vt, ids, source)
    radius = min(10., (times[-1]-times[0])/4)
    progress = np.median(offset[times>=times[-1]-radius])-np.median(offset[times<=times[0]+radius])
    report = dict(film=args.film, reference_sha256=sha, capture_sha256=digest(cap), reference_frames=total,
        video=visual, video_timestamp_anomalies=int((np.abs(np.diff(vt)-1/60)>.002).sum()),
        max_video_gap_ms=round(float(np.diff(vt).max())*1000, 3),
        audio_timestamp_gaps=int((np.diff(ct)>.015).sum()), audio_windows=len(matches), matched=len(times),
        audio_span_source_s=[round(float(matched.min()), 3), round(float(matched.max()), 3)],
        max_audio_match_interval_s=round(float(np.diff(times).max()), 3),
        progress_change_ms=round(float(progress)*1000, 3), offset_span_ms=round(float(np.ptp(offset))*1000, 3),
        offset_steps_over_10ms=int((np.abs(np.diff(offset))>.010).sum()),
        receiver_samples_outside_audio_brackets=int((~valid).sum()), sound_screen=mute)
    after = cap.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("capture changed during analysis")
    args.out.mkdir(parents=True)
    write(args.out/"audio.csv", matches)
    write(args.out/"holds.csv", rows)
    with (args.out/"samples.csv").open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("sample","receiver_s","source_index","in_audio_bracket"))
        w.writerows((i, round(float(t), 6), int(v) if v >= 0 else "", int(ok))
                    for i, (t,v,ok) in enumerate(zip(vt, ids, valid)))
    (args.out/"summary.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("film", choices=FILMS)
    cli.add_argument("capture", type=Path)
    cli.add_argument("--offset", type=float, default=0, help="estimated source seconds at receiver start")
    cli.add_argument("--library", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    run(cli.parse_args())
