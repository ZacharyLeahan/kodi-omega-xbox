#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check the recorded audit without an SDK, binaries or external Python modules."""
import csv
import json
from collections import Counter
from pathlib import Path
from slots import slots

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "report"


def table(name):
    with (OUT / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    if not __debug__:
        raise ValueError("Enable Python assertions")
    expected = list(slots())
    assert len(expected) == json.loads((ROOT / "abi.json").read_text())["slots"] == 357
    with (ROOT / "history.csv").open(encoding="utf-8", newline="") as f:
        hist = list(csv.DictReader(f))
    assert len(hist) == 41 and len({r["change"] for r in hist}) == 12
    rows = table("inventory")
    assert len(rows) == 369
    keys = {(r["group"], r["member"]): r for r in expected}
    for r in rows:
        fields = keys[r["group"], r["member"]]
        assert all(r[k] == str(v) for k, v in fields.items())
    picked = [r for r in rows if r["selected"]]
    assert len(picked) == 356 and all(r["ordinary"] and r["address"] for r in picked)
    for mode in ("gate", "ordinary"):
        meta = json.loads((OUT / (mode + ".json")).read_text())
        assert meta["assigned"] == len(picked) and meta["flags"] == "0x100b"
    isa = table("isa")
    assert [r["selected"] for r in isa] == [r["selected"] for r in picked]
    assert not any(r["unexpected"] or r["x87"] for r in isa)
    assert sum(bool(r["emms_sites"]) for r in isa) == 136
    assert all(bool(r["emms_sites"]) == (r["mmx"] == "1") for r in isa)
    tags = table("pixels")
    cases = {(r["group"], r["op"], r["width"], r["height"], r["x"], r["y"], r["misalign"])
             for r in tags}
    assert len(cases) == len(tags) == 1984
    assert all(r["tag"] == "0xffff" and r["uses_mmx"] == r["emms"] for r in tags)
    assert sum(int(r["emms"]) for r in tags) == 1974
    ids = table("inputs")
    assert len(ids) == 12 and sum(int(r["pictures"]) for r in ids) == 11656
    assert all(r["packets"] == r["pictures"] and len(r["visible"]) == 64 for r in ids)
    labels = [r["label"] for r in ids]
    untried = [r for r in picked if not any(int(r[tag] or 0) for tag in labels)]
    assert len(untried) == len(table("uncounted")) == 89
    assert [r["selected"] for r in untried] == [r["selected"] for r in table("uncounted")]
    phases = table("chroma")
    h264 = [r["label"] for r in ids if r["codec"] == "h264"]
    assert len(phases) == 384 and sum(any(int(r[tag]) for tag in h264) for r in phases) == 320
    for r in picked:
        if r["group"] != "h264chroma":
            continue
        group = [p for p in phases if p["op"] == r["op"] and p["width"] == r["width"]]
        assert len(group) == 64
        for tag in h264:
            assert sum(int(p[tag]) for p in group) == int(r[tag] or 0)
    totals = Counter()
    for r in table("requests"):
        totals[r["trace"]] += int(r["calls"])
    assert totals == {"match24": 222381, "match25": 317112}
    for name in totals:
        assert sum(int(r[name] or 0) for r in rows) == totals[name]
    assert sum(int(r["samples"]) for r in table("profiles")) == 12899
    assert sum(int(r["samples"]) for r in table("leaves")) == 12899
    assert sum(int(r["samples"]) for r in table("groups") if r["group"] == "all") == 12899
    assert sum(int(r["leaf"] or 0) for r in rows) == 1854
    assert sum(int(r["immediate_caller"] or 0) for r in rows) == 2449
    print("PASS 369 selections, 1984 pixel traces, 11656 host pictures, 539493 requests, 12899 samples")


if __name__ == "__main__":
    main()
