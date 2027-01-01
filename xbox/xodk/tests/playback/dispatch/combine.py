#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Join table selections, guarded tests, profile attributions and independent host counts."""
from pathlib import Path
from collections import Counter
import argparse
import csv
import json
import re
import shutil
from dispatch import write_csv
from measured import table


def key(r):
    return r["group"], r["member"], r["variant"]


def history(r):
    group, name, variant = key(r)
    width, op = r["width"], r["op"]
    actual = r["selected"].lstrip("_")
    if not actual:
        return "", "unused", "empty"
    if group == "h264qpel":
        return ("c7161bef" if width == "4" else "4011a764",
                f"{op}_h264_qpel{width}_mc{r['x']}{r['y']}_mmxext", "private n4.4 and Omega")
    if group == "h264chroma":
        return ("b03b45cf", actual.replace("uult_", "ff_"),
                "Omega 8-wide and n4.4 fallback" if width == "8" else "private n4.4")
    if group == "h264dsp":
        if op:
            if width == "2":
                return "", "C", "C"
            return "4618f36a", f"ff_h264_{op}_{width}_mmxext", "Omega" if width in ("16", "8") else "C"
        if "mbaff" in name:
            return "", "C", "C"
        if name == "loop_filter_strength":
            return "", "ff_h264_loop_filter_strength_mmxext", "private n4.4"
        if name.startswith("v_loop_filter_luma"):
            return "4618f36a", actual.replace("uult_", "").replace("v8_", "v_"), "private n4.4 split"
        if actual.startswith("uult_"):
            return "4618f36a", actual.replace("uult_", "ff_"), "private n4.4"
        if name == "luma_dc_dequant_idct":
            return "4618f36a", "ff_h264_luma_dc_dequant_idct_mmx", "C"
        return "", "C", "C"
    if group == "h264pred":
        if actual.endswith("_sse"):
            return "", actual, "FFmpeg SSE"
        if "_add[" not in name:
            i = int(name.split("[")[1][:-1])
            accelerated = {"4x4": (2, 3, 4, 5, 6, 7, 8),
                           "8x8l": (0, 1, 2, 3, 4, 5, 6, 8, 10),
                           "8x8": (0, 1, 3, 5), "16x16": (0, 1, 3)}
            if i in accelerated[op]:
                dropped = ((op == "16x16" and i in (0, 3))
                           or (op == "8x8" and i == 3) or (op == "8x8l" and i in (3, 4, 5, 6)))
                prev = actual.replace("_8_c", "_8_mmxext").replace("16x16_plane_", "16x16_plane_h264_")
                return "9bc52712" if dropped else "", "ff_" + prev, "C"
        return "", "C", "C"
    if group == "videodsp":
        if name == "prefetch":
            return "", "ff_prefetch_mmxext", "FFmpeg and separate Omega hints"
        return "19abc4c0", "emulated_edge_mc_sse", "C"
    if group == "hpeldsp":
        if width not in ("16", "8"):
            return "", "C", "C"
        phase = ("integer", "x", "y", "xy")[int(r["x"]) + 2 * int(r["y"])]
        approx = op == "avg" and phase == "xy"
        ext = op == "avg" or (op != "avg_no_rnd" and phase in ("x", "y"))
        typ = "MMXEXT" if ext else "MMX"
        # The old selectors depended on config and flags. Never infer exact rounding from a suffix.
        label = typ + (" approximate if not BITEXACT" if approx else "")
        path = "Omega" if actual.startswith(("p3_", "xbox_")) else "C"
        return "a51279bb" if not ext else "", label, path
    if group == "idctdsp":
        if "pixels_clamped" in name:
            return "bfb28b5c", "ff_" + name + "_mmx", "C"
        if variant == "xvid":
            suffix = name[4:]
            return "b2437a45", ("xvid_idct_mmxext" + suffix) if suffix else "ff_xvid_idct_mmxext", "C"
        return ("bfb28b5c" if name != "idct" else "", "ff_simple_" + name + "_mmx",
                "Omega MMX" if variant == "mpeg4" else "C")
    if group == "blockdsp" and "sse" in actual:
        return "", "outside audit", "FFmpeg SSE"
    return "", "outside audit", "C"


def hosts(root, out):
    samples = {}
    inputs, heights, adjacent = [], Counter(), Counter()
    for path in sorted(root.iterdir()):
        meta = json.loads((path / "summary.json").read_text())
        tag = path.name
        picture = meta["pictures"]
        inputs.append(dict(label=tag, **meta))
        stats, fractions = {}, Counter()
        with (path / "counts.csv").open(newline="") as f:
            for r in csv.reader(f):
                kind, codec, group, field = r[:4]
                n = int(r[-1])
                if codec != meta["codec"]:
                    raise ValueError("Source mismatch")
                if kind == "slot":
                    stats[group, field] = int(r[4])
                elif kind == "chroma":
                    fractions[field, int(r[4]), int(r[5])] += n
                elif kind == "height":
                    heights[group, field, int(r[4]), tag] += n
                elif kind == "pair" and group == r[5] == "h264chroma" and field == r[6]:
                    adjacent[field, tag] += n
        if not sum(stats.values()):
            raise ValueError("No calls")
        for (group, fld), count in stats.items():
            if group == "h264chroma" and sum(n for k, n in fractions.items() if k[0] == fld) != count:
                raise ValueError(f"Missing chroma samples for {fld}")
        samples[tag] = (codec, stats, fractions, picture)
    write_csv(out / "inputs.csv", inputs)
    write_csv(out / "heights.csv", (dict(group=g, member=m, height=h, label=t, calls=n)
                                   for (g, m, h, t), n in sorted(heights.items())))
    write_csv(out / "adjacent.csv", (dict(member=m, label=t, same_slot=n,
                                         per_picture=round(n / samples[t][-1], 4))
                                    for (m, t), n in sorted(adjacent.items())))
    return samples


def generate(a):
    new = table(a.gate / "dispatch.csv")
    old = table(a.measured / "cDeepColorLayout1344.csv")
    light = table(a.measured / "cDeepLightColorLayout1344.csv")
    ordinary = table(a.ordinary / "dispatch.csv")
    data = {key(r): r for r in table(a.gate / "isa.csv")}
    a.out.mkdir(exist_ok=False, parents=True)
    for path in (a.gate, a.ordinary):
        (a.out / (path.name + ".json")).write_bytes((path / "identity.json").read_bytes())
    calls = hosts(a.host, a.out)
    for stem in ("groups", "profiles", "requests", "traces"):
        shutil.copyfile(a.measured / (stem + ".csv"), a.out / (stem + ".csv"))
    for stem in ("isa", "pixels"):
        shutil.copyfile(a.gate / (stem + ".csv"), a.out / (stem + ".csv"))
    hits, direct = Counter(), Counter()
    n = 0
    leaves = Counter()
    for r in table(a.measured / "leaves.csv"):
        count = int(r["samples"])
        hits[r["entry"]] += count
        if r["evidence"] == "leaf":
            direct[r["entry"]] += count
        n += count
        leaves[r["category"], r["entry"], r["evidence"], r["leaf"]] += count
    write_csv(a.out / "leaves.csv", (dict(category=c, entry=e, evidence=m, leaf=f, samples=v,
                                           pct_of_worker=round(100*v/n, 4))
              for (c, e, m, f), v in leaves.most_common()))
    eligible = {(r["trace"], r["op"], r["width"], r["x"], r["y"]): int(r["calls"])
                for r in table(a.measured / "requests.csv")}
    rows = []
    for r, before, sparse, clean in zip(new, old, light, ordinary, strict=True):
        k = key(r)
        group, fld, variant = k
        if k != key(before) or k != key(clean) or k != key(sparse):
            raise ValueError("Different table keys")
        if before["selected"] != sparse["selected"] or r["selected"] != clean["selected"]:
            raise ValueError(f"Unexpected build selection change in {k}")
        hist, prev, owner = history(r)
        addr = r["selected"].lstrip("_")
        eligible_profile = addr and (group.startswith("h264") or group == "videodsp")
        inst = data.get(k, {})
        if inst.get("unexpected") or inst.get("x87"):
            raise ValueError("Check instruction requirements " + addr)
        isa = []
        if inst.get("mmx") == "1":
            isa.append("MMXEXT" if inst["mmxext"] else "MMX")
        if inst.get("sse"):
            isa.append("SSE1")
        row = dict(**r, ordinary=clean["address"], path=owner, removal=hist, historical=prev,
                   observed_ops="+".join(isa) or ("integer" if addr else ""),
                   emms_sites=len(inst.get("emms_sites", "").split()) if addr else "",
                   leaf=direct[addr] if eligible_profile else "",
                   immediate_caller=(hits[addr]-direct[addr]) if eligible_profile else "",
                   pct_of_worker=round(100*hits[addr]/n, 4) if eligible_profile else "")
        for trace in ("match24", "match25"):
            row[trace] = (eligible.get((trace, r["op"], r["width"], r["x"], r["y"]), "")
                          if group == "h264qpel" else "")
        for label, (_, stats, _, _) in calls.items():
            row[label] = stats.get((group, fld), "") if variant in ("", "mpeg4") else ""
        rows.append(row)
    write_csv(a.out / "inventory.csv", rows)
    write_csv(a.out / "uncounted.csv", (dict(group=r["group"], member=r["member"],
              variant=r["variant"], selected=r["selected"],
              status="bound but idle" if any(r[tag] != "" for tag in calls) else "no host binding")
              for r in rows if r["selected"] and not any(int(r[tag] or 0) for tag in calls)))
    phases = []
    for r in rows:
        if r["group"] != "h264chroma" or not r["selected"]:
            continue
        for y in range(8):
            for x in range(8):
                phase = dict(op=r["op"], width=r["width"], x=x, y=y)
                for tag, (codec, stats, fractions, _) in calls.items():
                    if codec == "h264":
                        phase[tag] = fractions[r["member"], x, y]
                phases.append(phase)
    write_csv(a.out / "chroma.csv", phases)
    print("slots", len(rows), "phases", len(phases), "profile samples", n)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("gate", "ordinary", "measured", "host", "out"):
        p.add_argument(name, type=Path)
    generate(p.parse_args())
