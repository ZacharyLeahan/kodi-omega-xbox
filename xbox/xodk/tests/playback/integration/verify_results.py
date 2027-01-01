#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Check the relationships between the public summaries. Raw HDMI replay is separate."""
import csv
import json
import math
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def table(path):
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    check(rows and all(None not in r and None not in r.values() for r in rows), str(path))
    return rows


def index(name, key):
    rows = table(RESULTS / (name + ".csv"))
    data = {row[key]: row for row in rows}
    check(len(data) == len(rows), name + " duplicate")
    return data


def numbered(film, score, clock, sound):
    label = film["label"]
    check(all(row["sha256"] == film["hdmi_sha256"] for row in (score, clock, sound)), label + " recording")
    n = int(film["expected"])
    unique = int(score["unique"])
    intervals = unique - 2
    holds = {int(t): int(count) for t, count in (h.split("x") for h in score["holds"].split())}
    check(n == 19037 and score["first"] == "0" and score["last"] == str(n - 1), label + " endpoints")
    check(unique + int(score["missing"]) == n and intervals == int(score["complete_intervals"])
          and sum(holds.values()) == intervals, label + " delivery")
    check(int(score["ideal"]) <= holds.get(2, 0) and
          int(score["holds_ge_100ms"]) == sum(v for k, v in holds.items() if k >= 6), label + " cadence")
    seconds = float(score["receiver_span_s"])
    check(math.isclose(float(score["source_span_s"]) / seconds, float(score["source_speed"]), abs_tol=1e-6)
          and abs(intervals / seconds - float(score["rate"])) < .001, label + " rate")
    check(int(clock["windows"]) >= int(clock["matched"]) >= 1000, label + " correlation coverage")
    check(sum(int(sound[k]) for k in ("compared", "quiet", "outside_or_uncertain")) == int(sound["windows"])
          and sound["injection_detected"] == "1", label + " audio gate")
    return (score["video_timing_valid"] == "1" and unique == n and int(score["ideal"]) == intervals and
            score["audio_gaps_ms"] == "none" and clock["capture_gap_windows"] == "0" and
            abs(float(score["source_speed"]) - 1) <= .001 and sound["deep_mutes"] == "0")


def main():
    images = json.loads((RESULTS / "builds.json").read_text())["images"]
    check(images["linked"]["code"] == images["repro"]["code"], "rebuild code mismatch")
    check(len({r["xbe"] for r in images.values()}) == len(images), "duplicate build")
    films = index("films", "label")
    donors = {r["sha256"]: r for r in table(HERE.parent / "vlc/inputs.csv")}
    peaks = index("peaks", "label")
    check(peaks.keys() == films.keys(), "peak set differs")
    scores = index("bunny", "capture")
    clocks = index("clocks", "capture")
    sound = index("sound", "label")
    check(scores.keys() == clocks.keys() == sound.keys() ==
          {k for k, r in films.items() if r["code"][1] == "B"}, "Bunny capture sets differ")
    check(len({r["hdmi_sha256"] for r in films.values()}) == len(films), "reused recording")
    for name, film in films.items():
        check(film["xbe"] in {r["xbe"] for r in images.values() if r["menus"] == "HD"}, name + " build")
        donor = donors[film["media"]]
        code = film["code"]
        check(re.fullmatch("[LN][BST][345]", code) and donor["filename"].startswith(code[1]) and
              donor["filename"].endswith("Q" + code[2] + ".mp4") and donor["frames"] == film["expected"],
              name + " wrong source")
        check(all(re.fullmatch("[a-f0-9]{64}", film[k]) for k in ("xbe", "hdmi_sha256")), name + " identity")
        peak = peaks[name]
        check(peak["rate"] == donor["fps"] and
              0 <= int(peak["normal"]) <= int(peak["matched"]) <= int(peak["rate"]),
              name + " peak sample counts")
        if name not in scores:
            motion = json.loads((RESULTS / (name + ".json")).read_text())
            check((motion["reference_sha256"], motion["capture_sha256"], motion["film"]) ==
                  (film["media"], film["hdmi_sha256"], code[1:]), name + " motion identities")
            video = motion["video"]
            check(video["two"] + video["three"] + video["other"] == video["interior_holds"]
                  and video["alternating"] <= video["adjacent_pairs"] <= video["interior_holds"]
                  and video["distinct_candidates"] <= int(film["expected"]), name + " motion counts")
            check(motion["sound_screen"]["injected_detected"], name + " insensitive sound screen")
        if name in scores:
            passed = numbered(film, scores[name], clocks[name], sound[name])
            print(name, "all consecutive two-tick holds and sound screen" if passed else "review exceptions")
            if name in ("controlB5", "shipB5", "finalB5", "shipB3", "finalB3"):
                check(passed == (name != "controlB5"), "matched control and candidate")
    check(films["controlB5"]["media"] == films["shipB5"]["media"] and
          films["controlB5"]["xbe"] != films["shipB5"]["xbe"], "invalid control")
    if "finalB5" in films:
        check(films["finalB5"]["media"] == films["controlB5"]["media"], "final Q5 changed")
    check(all(r["xbe"] == images["final-build"]["xbe"] for k, r in films.items()
              if k.startswith("final")), "mixed final XBE")
    controls = table(RESULTS / "controls.csv")
    for label in sorted({r["label"] for r in controls}):
        rows = [r for r in controls if r["label"] == label]
        check(len({r["recording"] for r in rows}) == 1 and len({r["xbe"] for r in rows}) == 1 and
              len({r["source"] for r in rows}) == 1, "mixed control recording")
        check(any(r["xbe"] == rows[0]["xbe"] and r["code"] == rows[0]["source"]
                  for r in films.values()), label + " missing film")
        check([r["action"] for r in rows] ==
              "open seek68 seek13 pause resume stop open seek88 seek28 pause resume stop".split(),
              label + " event order")
        for i, row in enumerate(rows):
            check(i == int(row["event"]), label + " event number")
            if row["action"].startswith("seek") and row["result"] == "progress":
                check(abs(float(row["error_ms"])) <= 2000/30, label + " stale landing")
    charts = table(RESULTS / "charts.csv")
    check(len(charts) == 6 and len({r["recording"] for r in charts}) == 6, "chart recordings")
    for code in ("m2420", "b2420", "h2460"):
        pair = [r for r in charts if r["chart"] == code]
        check({r["route"] for r in pair} == {"L", "N"} and len({r["source"] for r in pair}) == 1,
              code + " chart pairing")
        for row in pair:
            check(row["xbe"] == images["final-build"]["xbe"], code + " chart image")
            check(int(row["visible"]) == 24*int(code[3:]) and int(row["intervals"]) == int(row["visible"])-2
                  and int(row["best_phase"]) <= int(row["two_or_three"]) <= int(row["intervals"]),
                  code + " chart counts")
    sd = table(RESULTS / "sd.csv")
    check([(r["width"], r["height"]) for r in sd] ==
          [("720", "404"), ("1280", "720"), ("720", "480")], "SD source and displays")
    for row, build in zip(sd[1:], ("final-build", "sd-build")):
        check(row["xbe"] == images[build]["xbe"] and row["consecutive"] == "1"
              and row["unique"] == "600" and row["ideal"] == "598" and row["unresolved"] == "0",
              build + " SD evidence")
    youtube = json.loads((RESULTS / "youtube.json").read_text())
    for k, build in (("mainYT", "control"), ("nativeYT", "final-build")):
        entry = youtube[k]
        check(entry["xbe"] == images[build]["xbe"] and entry["subscriptions"]["ok"]
              and entry["idle"] and not entry["search"]["ok"] and not entry["play"]["ok"],
              "YouTube result changed")
    print("Consistent summaries:", len(films), "films,", len(controls), "actions, 6 charts, SD and YouTube")


if __name__ == "__main__":
    main()
