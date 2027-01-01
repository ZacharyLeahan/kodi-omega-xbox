#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate a numbered 720p clip or count source IDs in a 1:1 HDMI capture."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

FFMPEG = os.environ.get("FFMPEG", "ffmpeg")
ENCODERS = {
    "b": "libx264 -profile:v baseline -tune fastdecode -preset veryfast -crf 21 -refs 1 -bf 0",
    "h": "libx264 -preset veryfast -crf 22",
    "p": "mpeg4 -bf 0 -q:v 5",
    "m": "mpeg2video -q:v 5 -bf 2",
}


def generate(spec, output):
    codec, fps, seconds = spec[0], int(spec[1:3]), int(spec[3:])
    target = output / (spec + (".mpg" if codec == "m" else ".mp4"))
    output.mkdir(parents=True, exist_ok=True)
    vf = ["crop=1280:720:'if(lt(t,8),80,80+80*sin(4*t))':'if(lt(t,8),44,44+44*sin(7*t))'",
          "drawbox=x=72:y=60:w=384:h=32:color=black:t=fill",
          "drawbox=x=80:y=64:w=20:h=24:color=white:t=fill"]
    for i in range(13):
        vf.append(f"drawbox=x={106+26*i}:y=64:w=20:h=24:color=white:t=fill:enable='bitand(n,{1<<i})'")
    mux = "-c:a mp2 -f mpeg" if codec == "m" else "-c:a aac -movflags +faststart"
    subprocess.run([FFMPEG, "-nostdin", "-n", "-v", "error", "-f", "lavfi", "-i",
                    f"testsrc2=size=1440x810:rate={fps}", "-f", "lavfi", "-i",
                    "sine=frequency=330:sample_rate=48000", "-t", str(seconds),
                    "-vf", ",".join(vf), "-g", str(fps), "-threads", "4", "-c:v",
                    *ENCODERS[codec].split(), *mux.split(), "-ac", "2", "-b:a", "128k",
                    target], check=True)
    digest = hashlib.sha256()
    with target.open("rb") as data:
        for buf in iter(lambda: data.read(1024 * 1024), b""):
            digest.update(buf)
    print(target, digest.hexdigest())


def analyze(path, count, rate):
    # Do not let the decoder synthesize missing capture frames.
    raw = subprocess.check_output([FFMPEG, "-nostdin", "-v", "error", "-i", path,
                                   "-an", "-vf", "crop=384:4:72:74,format=gray",
                                   "-fps_mode", "passthrough", "-f", "rawvideo", "-"])
    ids = []
    invalid = 0
    for offset in range(0, len(raw), 1536):
        row = raw[offset:offset+384]
        if not (row[18] > 182 and row[4] < 70 and row[380] < 70):
            continue
        cells = row[44:357:26]
        if any(70 < v < 182 for v in cells):
            invalid += 1
            continue
        number = sum(1 << i for i, v in enumerate(cells) if v > 128)
        if number >= count:
            invalid += 1
            continue
        if not ids or ids[-1][1] != number:
            ids.append([offset // 1536, number])
    if not ids:
        raise SystemExit("No barcode. Check the input, 1280x720 capture and overscan.")
    missing = sorted(set(range(count)) - {n for _, n in ids})
    print(json.dumps(dict(capture_frames=len(raw)//1536, valid_transitions=len(ids)-1,
                          unique=count-len(missing), expected=count, missing=missing,
                          first=ids[0], last=ids[-1], ambiguous_or_out_of_range=invalid,
                          backward=sum(a[1] > b[1] for a, b in zip(ids, ids[1:])),
                          nominal_span_s=(ids[-1][0]-ids[0][0])/rate)))
    return ids


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", help="b2420 = Baseline 24 fps for 20 s. h, p and m select High, MPEG-4 or MPEG-2.")
    parser.add_argument("--output", type=Path, default=Path("build/pictures"))
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--rate", type=float, default=60, help="Capture fps for nominal span only")
    parser.add_argument("--no-b", action="store_true", help="Disable MPEG-2 B pictures")
    parser.add_argument("--timeline", type=Path, help="Optional [capture index, source index] pairs")
    args = parser.parse_args()
    if not re.fullmatch("[bhpm][1-9][0-9][1-9][0-9]{0,2}", args.spec) or args.rate <= 0:
        parser.error("Invalid clip code or capture rate")
    if args.no_b:
        if args.spec[0] != "m":
            parser.error("--no-b is for MPEG-2 fixtures")
        ENCODERS["m"] = ENCODERS["m"].replace("-bf 2", "-bf 0")
    count = int(args.spec[1:3]) * int(args.spec[3:])
    if count > 8192:
        parser.error("13-bit source counter would wrap")
    if args.capture:
        ids = analyze(args.capture, count, args.rate)
        if args.timeline:
            with args.timeline.open("x") as timeline:
                json.dump(ids, timeline)
    else:
        generate(args.spec, args.output)


if __name__ == "__main__":
    main()
