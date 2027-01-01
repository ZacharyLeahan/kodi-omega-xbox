#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Summarize an isolated counter log from one playback before a seek."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def summarize(lines, expected=None):
    rows = []
    for line in lines:
        fields = dict((key, int(value)) for key, value in re.findall(r"\b(\w+)=(\d+)", line))
        if "wall" not in fields or "ticks" not in fields:
            continue
        if rows and (fields["wall"] <= rows[-1]["wall"] or rows[-1]["done"]
                     or fields["ticks"] <= rows[-1]["ticks"]
                     or fields["decoded"] < rows[-1]["decoded"]):
            raise ValueError("Split runs, reboots and seeks before summarizing")
        if "media" in fields and fields["media"] > fields["wall"] + 500:
            raise ValueError("Expected a clip starting at zero. Check for seek or resume.")
        rows.append(fields)
    if len(rows) < 2:
        raise ValueError("At least two CPU samples are required")
    start, last = rows[0], rows[-1]
    span = last["ticks"] - start["ticks"]
    busy = span - (last["idle"] - start["idle"])
    if not 0 <= busy <= span or not last["wall"]:
        raise ValueError("Inconsistent timer values")
    report = dict(wall_s=last["wall"]/1000, cpu_window_s=span/1000,
                  cpu_pct=round(100*busy/span, 2), decoded=last["decoded"],
                  eof=bool(last["done"]))
    if "presented" in last:
        report.update(presented=last["presented"],
                      presented_fps=round(last["presented"]*1000/last["wall"], 3),
                      speed=round(last["media"]/last["wall"], 5),
                      min_free_mib=round(min(row["free"] for row in rows)/1024, 2),
                      underruns=last["underruns"], late=last["late"], overflow=last["drops"])
        if expected is not None and last["done"]:
            report["expected_minus_presented"] = expected - last["presented"]
    else:
        report["decode_only_fps"] = round(last["decoded"]*1000/last["wall"], 3)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("xbe", type=Path)
    parser.add_argument("--expected", type=int)
    options = parser.parse_args()
    report = summarize(options.log.read_text(encoding="utf-8").splitlines(), options.expected)
    report["xbe_sha256"] = hashlib.sha256(options.xbe.read_bytes()).hexdigest()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
