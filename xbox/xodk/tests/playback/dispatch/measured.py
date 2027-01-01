#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Read captured physical traces. Distinguish eligible calls from sampled PCs."""
import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import struct
import sys
from bisect import bisect_left
from dispatch import sha, write_csv, Xbox
from isa import Flow
from slots import slots

HERE = Path(__file__).resolve().parent


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def requests(a):
    assembly = a.p3 / "assembly"
    identity, = [r for r in table(assembly / "identities.csv") if r["name"] == "probeCombo"]
    for kind in ("exe", "xbe"):
        if sha(a.traces / ("probeCombo." + kind)) != identity[kind]:
            raise ValueError("Mismatch " + kind)
    details, ids = [], []
    for label in ("match24", "match25"):
        f = a.traces / (label + ".requests")
        raw = f.read_bytes()
        n, lost, frames, version = struct.unpack_from("<4I", raw)
        captured, = [r for r in table(assembly / "locality.csv")
                     if r["trace"] == label and r["order"] == "V_first"]
        if (lost or n != int(captured["requests"]) or frames != 115
                or version != 1 or len(raw) != 16 + 8 * n):
            raise ValueError("Invalid request trace")
        hits = Counter()
        pixels = 0
        for key, epoch in struct.iter_unpack("<II", raw[16:]):
            w = 16 if key & 1 << 25 else 8
            op = "avg" if key & 1 << 26 else "put"
            p = (key >> 21) & 15
            ref, current = epoch & 65535, epoch >> 16
            if not p or not (0 < ref < current <= frames):
                raise ValueError("Invalid request key")
            hits[op, w, p] += 1
            pixels += w * w
        if pixels != int(captured["output_pixels"]):
            raise ValueError("Unexpected pixel total")
        for op in ("put", "avg"):
            for w in (16, 8):
                for p in range(1, 16):
                    calls = hits[op, w, p]
                    details.append(dict(trace=label, op=op, width=w, x=p%4, y=p//4,
                                        calls=calls, per_picture=round(calls/frames, 3),
                                        eligible_pct=round(100*calls/n, 4)))
        ids.append(dict(trace=label, source=sha(f), pictures=frames, eligible=n, lost=lost,
                        pixels=pixels, xbe=identity["xbe"], exe=identity["exe"]))
    write_csv(a.out / "requests.csv", details)
    write_csv(a.out / "traces.csv", ids)


def nearest(stack, names):
    leaf = stack[0][0]
    if leaf in names:
        return leaf, "leaf"
    if len(stack) > 1 and stack[1][0] in names:
        return stack[1][0], "caller"
    return "", ""


def profiles(a):
    # Reuse the checked Omega XODK parser and the published worker windows.
    sys.path.insert(0, str(a.p3))
    from analyze import bodies, sample_read
    total = Counter()
    raw = Counter()
    categories = defaultdict(Counter)
    ids = []
    images = {}
    for label in ("ox25cache", "ox25light", "ox25stalls", "ox25bus"):
        root = a.p3 / label
        info = json.loads((root / "summary.json").read_text())
        capture = a.captures / info["capture"]
        b = info["binary"]
        exe, xbe = a.images / b["symbol_image"], a.images / b["xbe_image"]
        if sha(capture) != info["capture_sha256"]:
            raise ValueError("Unexpected profile " + label)
        if exe not in images:
            if sha(exe) != b["symbol_sha256"] or sha(xbe) != b["xbe_sha256"]:
                raise ValueError("Mismatched profile image " + label)
            image = Xbox(exe, xbe, a.nm)
            if image.call("av_get_cpu_flags") != 0x100b:
                raise ValueError("Unexpected CPU flags")
            tables = image.tables()
            write_csv(a.out / (exe.stem + ".csv"), tables)
            candidates = {row["selected"][1:] for row in tables
                          if row["selected"] and (row["group"].startswith("h264")
                                                  or row["group"] == "videodsp")}
            images[exe] = image, Flow(image), candidates
        image, flow, names = images[exe]
        profile = json.loads(capture.read_text(encoding="utf-8-sig"))
        tid = int(info["timeline"]["worker_tid"], 16)
        samples = sorted((r for r in sample_read(profile, bodies(profile)) if r[1] == tid),
                         key=lambda r: r[0])
        ticks = [r[0] / (733333333.333333/1000) for r in samples]
        windows = [r for r in table(root / "packet-pmc.csv") if 170 <= int(r["pts"]) // 512 < 330]
        if len(windows) != 160:
            raise ValueError("Unexpected window size")
        chosen = set()
        for packet in windows:
            start = float(packet["tsc_ms"])
            end = start + float(packet["wall_ms"])
            for idx in range(bisect_left(ticks, start), bisect_left(ticks, end)):
                if idx in chosen:
                    raise ValueError("Overlapping packet windows")
                chosen.add(idx)
                ts, thread, stack, pc, level, gpu, delta, category = samples[idx]
                op = "-"
                if image.start <= pc < image.end:
                    _, _, op, _ = flow.instruction(pc)
                leaf = stack[0][0]
                caller = stack[1][0] if len(stack) > 1 else ""
                entry, method = nearest(stack, names)
                if category == "other" and re.match(r"(?:ff_)?pred(?:4x4|8x8|16x16)", leaf):
                    category = "intra"
                raw[label, category, entry, method, leaf, caller, op] += 1
                total[category] += 1
                for group in ("all", packet["input_type"], label):
                    categories[group][category] += 1
        ids.append(dict(trace=label, samples=len(chosen), rate=info["hz"], packet_windows=len(windows),
                        capture=info["capture_sha256"], xbe=b["xbe_sha256"], exe=b["symbol_sha256"]))
    expected = table(a.p3 / "sample-leaves.csv")[0]
    n = total.total()
    if n != int(expected["n"]):
        raise ValueError(f"Unmatched sample count {n}")
    for cat in ("qpel", "chroma_mc", "idct", "weight", "edge_copy", "deblock"):
        if total[cat] != int(expected[cat]):
            raise ValueError("Unexpected sample category " + cat)
    write_csv(a.out / "profiles.csv", ids)
    write_csv(a.out / "groups.csv", (dict(group=g, category=k, samples=v, total=c.total(),
                                            pct=round(100*v/c.total(), 4))
              for g, c in categories.items() for k, v in c.most_common()))
    write_csv(a.out / "leaves.csv", (dict(trace=label, category=cat, entry=entry, evidence=method,
                                            leaf=leaf, caller=caller, instruction=op, samples=v)
              for (label, cat, entry, method, leaf, caller, op), v in raw.most_common()))
    print("Verified", n, "decoder-worker samples", dict(total))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("traces", type=Path)
    parser.add_argument("captures", type=Path)
    parser.add_argument("images", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--p3", type=Path, default=HERE.parent / "p3")
    parser.add_argument("--nm", default="llvm-nm")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    requests(args)
    profiles(args)
