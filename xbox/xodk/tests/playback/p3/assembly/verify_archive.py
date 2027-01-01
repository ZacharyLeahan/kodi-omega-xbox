# SPDX-License-Identifier: GPL-2.0-or-later
"""Run beside the assembly CSVs with Python 3.11+. Does not need hardware."""
import csv
import hashlib
import struct
from collections import defaultdict
from pathlib import Path

base = Path(__file__).resolve().parent

def rows(name):
    with (base / (name + ".csv")).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))

def check():
    builds = {r["name"] for r in rows("identities")}
    runs = defaultdict(list)
    for r in rows("runs"):
        runs[r["tag"]].append(r)
        assert r["output_frames"] == r["packets"]
        assert r["layout_fallback"] == "0"
    for r in rows("dispatch"):
        assert r["build"] in builds
        assert r["mask"] == r["programmed"]
        run = runs[r["test"]][int(r["pass_index"])]
        assert r["mask"] == run["mask"]
    for r in rows("verification"):
        assert {int(item["visible_check"]) for item in runs[r["test"]]} == {
            int(r["visible_signature"], 16)
        }
    for tag, series in runs.items():
        pkts = rows(tag + "-packets")
        assert int(pkts[-1]["size"]) == 0
        digest = hashlib.sha256(b"".join(
            struct.pack("<ii", int(p["pts"]), int(p["size"])) for p in pkts
        )).hexdigest()
        assert all(int(r["packets"]) + 1 == len(pkts) and
                   r["signature"] == digest for r in series)
        control = sum(float(p["m0"]) for p in pkts)
        for r in rows("blocks"):
            if r["tag"] != tag:
                continue
            total = sum(float(p["m" + r["mask"]]) for p in pkts)
            assert abs(total - float(r["TSC_ms"])) <= 0.001 + 0.000051 * len(pkts)
            assert abs(100 * (control / total - 1) - float(r["mean_gain_pct"])) < 0.002
    for r in rows("stretches"):
        pkts = rows(r["tag"] + "-packets")
        times = [float(p["m" + r["mask"]]) for p in pkts[:-1]]
        index = int(r["slow100_start"])
        window = sum(times[index:index + 100])
        assert abs(100000 / window - float(r["slow100_fps"])) < 0.001
        assert max(sum(times[i:i + 100]) for i in range(len(times) - 99)) == window
    for r in rows("camera"):
        assert int(r["expected"]) == int(r["identified"])
        assert int(r["missing"]) == 0 and int(r["ambiguous_onsets"]) == 0
        assert abs((int(r["identified"]) - 1) / float(r["elapsed_s"]) -
                   float(r["visible_fps"])) < 0.001
    reference = {}
    for r in rows("host"):
        assert reference.setdefault(r["fixture"], r["visible_sha256"]) == r["visible_sha256"]
    print(f"Verified {len(runs)} groups, {sum(map(len, runs.values()))} passes, "
          f"{len(rows('camera'))} matched camera windows and {len(reference)} host sources.")

if __name__ == "__main__":
    check()
