#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare single-thread visible bytes with and without the host counters."""
import csv
import json
import hashlib
import subprocess
import sys
from pathlib import Path


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(exe, media, out, n, fast):
    if not media.is_file():
        raise ValueError(media)
    def decode(enabled):
        result = subprocess.check_output([exe, media, str(n), str(enabled), str(fast)],
                                         text=True, timeout=300)
        if not result.startswith("output,"):
            raise ValueError("No decode output")
        return result.splitlines()
    stock = decode(0)
    replay = decode(1)
    if stock != replay[:1] or not any(row.startswith("slot,") for row in replay):
        raise ValueError("Instrumentation changed visible video or produced no counters")
    row = stock[0].split(",")
    info = dict(file=media.name, source=sha(media), mode="fast" if fast else "normal",
                codec=row[1], width=int(row[2]), height=int(row[3]), packets=int(row[4]),
                pictures=int(row[5]), i=int(row[6]), p=int(row[7]), b=int(row[8]), visible=row[9])
    out.mkdir(parents=True, exist_ok=False)
    (out / "counts.csv").write_text("\n".join(replay[1:]) + "\n", newline="\n")
    (out / "summary.json").write_text(json.dumps(info, indent=2) + "\n", newline="\n")
    print(out.name, info["pictures"], info["visible"], flush=True)


if __name__ == "__main__":
    if len(sys.argv) not in (5, 6) or len(sys.argv) == 6 and sys.argv[5] != "--fast":
        sys.exit("usage: run.py meter.exe input.mp4 new_output packets [--fast]")
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), Path(sys.argv[3]),
        int(sys.argv[4]), int("--fast" in sys.argv))
