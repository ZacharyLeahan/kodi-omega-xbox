#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Reconcile the C gate and i686 traces. Work estimates exclude the caller and cache."""
import argparse
import csv
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent


def indexed(source, fields):
    data = {}
    with source.open() as f:
        for row in csv.DictReader(f):
            key = tuple(row[k] for k in fields)
            if key in data:
                raise ValueError(("Duplicate", source, key))
            data[key] = row
    return data


def summary(report, dispatch):
    host = indexed(report/"host.csv", ["label"])
    inputs = indexed(dispatch/"report/inputs.csv", ["label"])
    phases = indexed(report/"phases.csv", ["label", "op"])
    trace = indexed(report/"trace.csv", ["op", "x", "y", "misalign"])
    base = indexed(dispatch/"report/pixels.csv", ["group", "op", "width", "height", "x", "y", "misalign"])
    if len(host)*2 != len(phases) or len(trace) != 256:
        raise ValueError("Missing coverage")
    for (label,), info in host.items():
        control = inputs[(label,)]
        if control["codec"] != "h264" or not all(control[k] == info[k] for k in ("visible", "pictures")):
            raise ValueError(("Mismatch", label))
        frames = int(info["pictures"])
        pairs = int(info["pairs"])
        if sum(int(info[k]) for k in ("edge16", "other", "smaller", "put", "avg")) != pairs:
            raise ValueError(("Gate sum", label))
        for op in ("put", "avg"):
            hist = phases[label, op]
            calls = old = new = resets = 0
            for i in range(64):
                x, y = str(i & 7), str(i >> 3)
                n = int(hist[x+y])
                if n < 0:
                    raise ValueError("Negative frequency")
                counts = []
                for offset in ("0", "3"):
                    row = trace[(op, x, y, offset)]
                    ref = base[("h264chroma", op, "8", "8", x, y, offset)]
                    a, b = int(row["before"]), int(row["after"])
                    e, f = int(row["old_emms"]), int(row["new_emms"])
                    if a != 2*int(ref["instructions"]) or e != 2*int(ref["emms"]) or e != 2*f:
                        raise ValueError(("Control mismatch", row))
                    counts.append((a, b, e-f))
                if counts[0] != counts[1]:
                    raise ValueError(("Alignment affects estimate", label))
                calls += n
                old += n*a
                new += n*b
                resets += n*(e-f)
            if calls != int(info[op]):
                raise ValueError(("Phase sum", label, op))
            if calls:
                yield dict(label=label, op=op, frames=frames, eligible=calls, inc_integer=int(hist["00"]),
                           per_frame=round(calls/frames, 2), emms_saved_per_frame=round(resets/frames, 2),
                           insn_before=old, insn_after=new, insn_saved_per_frame=round((old-new)/frames, 2))


def linked(report):
    trace = indexed(report/"trace.csv", ["op", "x", "y", "misalign"])
    blocks = indexed(report/"linked.csv", ["path", "direction", "phase_x", "phase_y"])
    if len(blocks) != 1024:
        raise ValueError("Missing or extra linked records")
    for path in ("direct", "edge", "16x8", "complex"):
        for direction in ("L0", "L1", "average", "weighted"):
            net = []
            overhead = set()
            for p in range(64):
                r = blocks[path, direction, str(p&7), str(p>>3)]
                ops = []
                if path == "direct":
                    if direction != "L1":
                        ops.append(("put", p))
                    if direction != "L0":
                        ops.append(("avg" if direction == "average" else "put", (11*p+19)&63))
                body = clean = 0
                for op, phase in ops:
                    t = trace[(op, str(phase&7), str(phase>>3), "0")]
                    body += int(t["before"]) - int(t["after"])
                    clean += int(t["old_emms"]) - int(t["new_emms"])
                for op in ("put", "avg"):
                    if int(r["uv_"+op]) != sum(name == op for name, _ in ops):
                        raise ValueError(("Wrong linked helper", r))
                if int(r["old_emms"]) - int(r["new_emms"]) != clean:
                    raise ValueError(("MMX transitions differ", r))
                saved = int(r["old_insn"])-int(r["new_insn"])
                net.append(saved)
                overhead.add(body-saved)
            if len(overhead) != 1:
                raise ValueError(("Unexpected phase sensitivity", path, direction, overhead))
            print(path, direction, min(net), round(mean(net), 2), max(net), "caller cost", overhead.pop())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report", type=Path, default=HERE/"report")
    p.add_argument("--dispatch", type=Path, default=HERE.parent/"dispatch")
    p.add_argument("--write", type=Path, help="emit summary to a new CSV instead of checking saved report")
    a = p.parse_args()
    rows = list(summary(a.report, a.dispatch))
    linked(a.report)
    if a.write:
        with a.write.open("x", newline="") as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            wr.writeheader()
            wr.writerows(rows)
    else:
        with (a.report/"work.csv").open() as f:
            expected = list(csv.DictReader(f))
        if expected != [{k:str(v) for k, v in row.items()} for row in rows]:
            raise ValueError("Saved work totals differ")
        print("PASS paired U/V control, gates and weighted instructions")
