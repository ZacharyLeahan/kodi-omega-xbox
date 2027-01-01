#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build a disposable playback candidate from one local commit. No download or deployment."""
from pathlib import Path
import argparse
import json
import os
import sys

import kernels
import link
import linked
import observer
import replacements
import snapshot
import verify

HERE = Path(__file__).resolve().parent
RECIPE = ("alignment.cpp", "kernels.py", "snapshot.py", "release.py", "link.py",
          "linked.py", "observer.py", "replacements.py", "verify.py")


def parse():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=HERE.parents[4], help="Omega repository root")
    p.add_argument("--rev", default="HEAD", help="local commit to stage")
    p.add_argument("--out", type=Path, required=True, help="new isolated output directory")
    p.add_argument("--deps-cache", type=Path, required=True,
                   help="CMakeCache.txt from a matching offline XODK build, source paths only")
    p.add_argument("--pins", type=Path, default=HERE / "pins.json",
                   help="reviewed input lock file for this experiment")
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--ring", action="store_true", help="enable the three-set direct renderer")
    p.add_argument("--lean", action="store_true", help="bound FFmpeg custom AVIO buffer growth")
    p.add_argument("--disk", action="store_true", help="enable the optional local disk reader")
    p.add_argument("--align", action="store_true", help="align disk reads to 4 KiB (implies --disk)")
    p.add_argument("--cap", action="store_true", help="cap CFile fallback reads at 64 KiB")
    p.add_argument("--part2", action="store_true", help="rebuild and pin the VLC and motion pair")
    p.add_argument("--pace", action="store_true", help="schedule presentation at absolute vblanks")
    p.add_argument("--priority", action="store_true", help="lower the HD movie decoder thread priority")
    p.add_argument("--replace", action="append", nargs=3, metavar=("MEMBER", "OBJECT", "SHA256"),
                   default=[], help="link a verified libavcodec replacement before the archive")
    p.add_argument("--mode", choices=("ordinary", "selector", "both", "measured"), default="ordinary",
                   help="ordinary with optional RPC selector, both, or a separate measured build")
    p.add_argument("--check-only", action="store_true", help="stop after staging and host checks")
    return p.parse_args()


def main(args):
    if os.name != "nt" or sys.version_info < (3, 11) or not __debug__:
        raise ValueError("Run on Windows with CPython 3.11+ and assertions enabled")
    if args.jobs < 1:
        raise ValueError("--jobs must be positive")
    args.disk = args.disk or args.align
    if args.part2 and args.replace:
        raise ValueError("Select --part2 or explicit --replace inputs")
    repo = args.repo.resolve(strict=True)
    out = args.out.resolve()
    deps = link.offline(args.deps_cache)
    external = [kernels.source(v) for v in ("FFMPEG_PREFIX", "FFMPEG_REF", "FFMPEG_44",
                "KODI_XBOX_XSSH_PREFIX", "XODK_SDK", "XODK_SOURCE", "LLVM_BIN")]
    if os.environ.get("CGLM_ROOT"):
        external.append(kernels.source("CGLM_ROOT"))
    measured = args.mode == "measured"
    if measured and os.environ.get("SDL_SOURCE"):
        external.append(kernels.source("SDL_SOURCE"))
    if any(out.is_relative_to(p) for p in [*external, *deps.values()]):
        raise ValueError("Keep the output separate from all compiler and source inputs")
    if out.is_relative_to(repo) and not out.is_relative_to(repo / "xbox/build"):
        raise ValueError("For in-tree output, choose a new directory under xbox/build")
    out.mkdir(parents=True, exist_ok=False)
    os.environ["PATH"] = str(kernels.source("LLVM_BIN")) + os.pathsep + os.environ["PATH"]
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    for name in ("TEMP", "TMP", "TMPDIR"):
        os.environ[name] = str(out)
    lock = args.pins.resolve(strict=True)
    observed = verify.inputs(deps)
    report = {"inputs": observed, "pins_sha256": kernels.digest(lock), "packages": {},
              "recipe": {file: verify.text_id(HERE / file) for file in RECIPE},
              "options": {key: getattr(args, key) for key in
                          ("ring", "disk", "align", "cap", "lean", "part2", "pace", "priority", "mode")}}

    def save():
        (out / "manifest.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n",
                                            encoding="utf-8", newline="\n")

    save()
    verify.check(lock, observed)
    commit, xbox, stage = snapshot.snapshot(repo, out, args.rev)
    report["commit"] = commit
    save()
    snapshot.apply(stage, xbox, args.ring, args.disk, args.cap, args.align, measured)
    snapshot.schedule(stage, xbox / "xodk/tests/playback/pacing", args.pace, args.priority)
    recipe = xbox / "xodk/player/pentium3-trial"
    avio = xbox / "xodk/tests/playback/avio" if args.lean else None
    work = out / "k"
    work.mkdir()
    objects = kernels.trial(work, recipe, args.ring, avio)
    report["code"] = verify.objects(objects)
    save()
    verify.check(lock, report["code"])
    specs = (replacements.part2(xbox / "xodk/tests/playback", out / "part2", lock)
             if args.part2 else args.replace)
    optional, members = replacements.prepare(out / "extra", specs)
    report["replacements"] = members
    # Keep the same order as the measured decoder trials.
    objects[3:3] = optional
    probes = observer.build(xbox / "xodk/tests/playback", out / "observer") if measured else []
    report["observers"] = verify.objects(probes)
    save()
    verify.check(lock, report["observers"])
    if args.check_only:
        print("Staging, code identity and host checks passed. No application built.")
        return
    modes = ("ordinary", "selector") if args.mode == "both" else (args.mode,)
    for mode in modes:
        selector = mode == "selector"
        link.configure(out, xbox, stage, objects + probes, deps, selector, measured)
        link.build(out, args.jobs)
        report["headers"] = verify.audit(out, stage, objects + probes, selector,
                                         args.disk, args.priority, measured)
        exe, xbe = link.package(out, xbox, stage, out / mode, measured)
        report["packages"][mode] = {"exe": kernels.digest(exe), "xbe": kernels.digest(xbe),
                                    "probes": observer.inspect(exe, measured),
                                    "linked": linked.audit(exe, objects, args.pace)}
        save()
        print("Verified", mode, xbe, report["packages"][mode]["xbe"], flush=True)


if __name__ == "__main__":
    main(parse())
