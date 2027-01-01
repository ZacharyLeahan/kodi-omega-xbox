# SPDX-License-Identifier: GPL-2.0-or-later
"""Read complete 36-byte event traces. No console access or external modules."""
from pathlib import Path
import argparse
import hashlib
import json
import statistics
import struct

HEAD = struct.Struct("<64I")
EVENT = struct.Struct("<9I")
MODES = {0: "untagged", 0xA1: "control", 0xA2: "retire"}
DEFAULT_WINDOWS = [(0,20),(543,562),(586,605),(848,867)]


def summarize(blob, windows=DEFAULT_WINDOWS):
    if len(blob) < HEAD.size:
        raise ValueError("short header")
    h = HEAD.unpack_from(blob)
    count, direct = h[23], h[55]
    if (h[0] != 0x464D4F31 or h[45] != EVENT.size or not 1 <= count <= 24000
            or len(blob) != HEAD.size + count * EVENT.size or direct > count or h[24]):
        raise ValueError("unrecognized, overrun or incomplete audit trace")
    tag = h[62] >> 24
    if tag not in MODES or (not tag and (h[56] or h[62])):
        raise ValueError("unexpected reserved words")
    rows = list(EVENT.iter_unpack(blob[HEAD.size:]))
    complete = [r for r in rows if r[5] and r[6]]
    copies = count - direct
    out = dict(sha256=hashlib.sha256(blob).hexdigest(), mode=MODES[tag],
               width=h[2], height=h[3], fps=h[4]/1000, eof=bool(h[22]),
               draws=count, direct=direct, copied=copies, shown=len(complete),
               unique_pts_shown=len({r[0] for r in complete}), swap_fail=h[29],
               waiting=h[48], low_kib=h[14], lead_limit=h[34],
               mixer_missing_ms=round(h[59]*1000/h[61], 2) if h[61] else None)
    if tag:
        non_dma, busy = h[56] & 65535, h[56] >> 16
        retired, slots = h[62] & 65535, (h[62] >> 16) & 255
        if (non_dma + busy > copies or retired > count or slots > 24
                or (tag == 0xA1 and retired) or (direct and not slots)):
            raise ValueError("inconsistent lease counters")
        out.update(no_bank_match=non_dma, all_sets_busy=busy, other_copy=copies-busy-non_dma,
                   retired=retired, slots=slots)
    # Draw duration is wall time. The event ABI lacks a direct flag per event.
    # Only show timing clusters when they are distinct and their aggregate
    # sizes agree with the actual direct / copy totals. Never infer a cause.
    quick = [r[7] for r in rows if r[7] <= 2000]
    slow = [r[7] for r in rows if r[7] > 2000]
    clusters = None
    if quick and slow and len(quick)==direct and min(slow)-max(quick) >= 1000:
        ref = statistics.median(quick)
        clusters = dict(max_quick_us=max(quick), min_slow_us=min(slow),
                        median_quick_us=ref, median_slow_us=statistics.median(slow),
                        first64="".join("D" if r[7]<=2000 else "c" for r in rows[:64]), windows=[])
        for start,end in windows:
            part = [r[7] for r in rows if start*1e6 <= r[0] < end*1e6]
            if part:
                tail = [t for t in part if t > 2000]
                clusters["windows"].append(dict(start_s=start,end_s=end,draws=len(part),
                       slow=len(tail),slow_excess_ms=round((sum(tail)-ref*len(tail))/1000,2)))
    out["timing_inference_only"] = clusters
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, nargs="+")
    parser.add_argument("--window", nargs=2, type=float, action="append", metavar=("START","END"))
    args = parser.parse_args()
    for path in args.trace:
        try:
            data = summarize(path.read_bytes(), args.window or DEFAULT_WINDOWS)
        except ValueError as exc:
            raise SystemExit(f"{path.name} {exc}") from exc
        print(json.dumps(dict(name=path.name, **data), separators=(",",":")))


if __name__ == "__main__":
    main()
