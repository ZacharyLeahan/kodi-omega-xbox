#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Read spatial/collect.py records made by the 1,408-pitch UV runner."""
import argparse
from collections import defaultdict
import hashlib
import importlib.util
import json
import math
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
LABELS = ("control", "spatial", "uv", "spatial_uv")
PROBE = "c6f6a9421661495d0b2b59eb75edad79ede8fec37bcd6385d5ebfe523cb86886"


def extrema(elapsed, count):
    sums = [0.0]
    for t in elapsed:
        sums.append(sums[-1]+t)
    worst, index = max((sums[i+count]-sums[i], i) for i in range(len(elapsed)-count+1))
    return index, round(worst, 3)


def effects(run, results, fps):
    size = len(results[0][2])
    sections = [(0, size)]
    if size >= 1100:
        sections.append((553, 1017) if fps == 24 else (648, 1100))
    for start, end in sections:
        times = defaultdict(list)
        for row, _, elapsed in results:
            times[row["variant"]].append(math.fsum(elapsed[start:end]))
        for base, variant in (("control", "uv"), ("spatial", "spatial_uv"), ("control", "spatial"),
                              ("uv", "spatial_uv"), ("control", "spatial_uv")):
            if base not in times or variant not in times:
                continue
            ctrl, cand = times[base], times[variant]
            if len(ctrl) != len(cand):
                raise ValueError("Each arm needs the same number of passes")
            # Compare first instance with first, second with second. Reverse
            # order ABBA alternates which measurement ran earlier in a pair.
            pct = [100*(a/b-1) for a, b in zip(ctrl, cand)]
            gain = 100*(mean(ctrl)/mean(cand)-1)
            yield dict(run=run, first=start, end_exclusive=end, control=base, variant=variant,
                       repetitions=len(ctrl), control_ms=round(mean(ctrl), 3), variant_ms=round(mean(cand), 3),
                       throughput_gain_pct=round(gain, 4),
                       smallest_pair_pct=round(min(pct), 4), largest_pair_pct=round(max(pct), 4),
                       faster_pairs=sum(p>0 for p in pct),
                       mean_ms_saved_per_frame=round((mean(ctrl)-mean(cand))/(end-start), 5),
                       decoder_budget_ms=round(1000*(end-start)/fps, 3))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("files", type=Path, nargs="+", help="spatial/collect.py JSON files with adjacent .bin")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--xbe", type=Path, required=True, help="saved executable used for these captures")
    p.add_argument("--expect", default=PROBE, help="SHA256 for an independent build")
    p.add_argument("--spatial", type=Path, default=HERE.parent/"spatial")
    args = p.parse_args()
    spec = importlib.util.spec_from_file_location("base_score", args.spatial/"score.py")
    score = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(score)
    score.LABELS = LABELS
    xbe = hashlib.sha256(args.xbe.read_bytes()).hexdigest()
    score.require(xbe == args.expect.lower(), "XBE identity differs")
    args.out.mkdir(parents=True, exist_ok=False)
    table, extremes = [], []
    identities = {"image": xbe, "pitch": 1408, "selectors": LABELS, "runs": {}}
    seen = set()
    for index, path in enumerate(args.files):
        data = score.read(path, False)
        first = data[0][0]
        fps = score.SOURCES[first["source"]]
        name = f"{index + 1:02d}-{first['source']}"
        binary = hashlib.sha256(path.with_suffix(".bin").read_bytes()).hexdigest()
        score.require(binary not in seen, "Repeated binary trace")
        seen.add(binary)
        identities["runs"][name] = {"binary": binary, "record": hashlib.sha256(path.read_bytes()).hexdigest(),
                                     "source_packets": first["stream_sha256"]}
        score.emit(args.out/f"{name}-passes.csv", [row for row, _, _ in data])
        score.emit(args.out/f"{name}-phases.csv", list(score.compare(data)))
        print(name, first["packets"], "packets", first["stream_sha256"])
        if first["checked"]:
            score.require(first["pixel_signature"] != 0x31415926, "Missing signature")
            print("PASS signature", first["pixel_signature"])
            continue
        for row, _, elapsed in data:
            for count in (fps, 100):
                if count <= len(elapsed):
                    i, time = extrema(elapsed, count)
                    extremes.append(dict(run=name, index=row["run"], variant=row["variant"], count=count,
                                        first=i, end_exclusive=i+count, elapsed_ms=time,
                                        decoder_fps=round(count*1000/time, 3)))
        for e in effects(name, data, fps):
            table.append(e)
            print(e["control"], e["variant"], e["first"], e["end_exclusive"],
                  e["throughput_gain_pct"], "%", e["faster_pairs"], "/", e["repetitions"])
    score.emit(args.out/"changes.csv", table)
    score.emit(args.out/"hardest.csv", extremes)
    (args.out/"identity.json").write_text(json.dumps(identities, indent=2)+"\n", newline="\n")


if __name__ == "__main__":
    main()
