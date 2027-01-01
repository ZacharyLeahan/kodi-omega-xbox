#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Run the live XboxMP4 worker with deterministic host-side clock and device shims."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
CORES = HERE.parents[3] / "port/xbmc/cores"


def method(source, name):
    signature = f"bool CXboxMP4::{name}("
    if source.count(signature) != 1:
        raise ValueError(f"Review the {name} test fixture against XboxMP4.cpp")
    start = source.index(signature)
    end = source.index("\n}\n", start) + 3
    return source[start:end].replace("std::chrono::steady_clock", "SimClock")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=os.environ.get("CXX", "g++"))
    args = parser.parse_args()
    source = (CORES / "XboxMP4.cpp").read_text(encoding="utf-8")
    worker = method(source, "Present") + method(source, "Run")
    shims = (HERE / "handoff_worker.cpp").read_text(encoding="utf-8")
    marker = "// Inject the production Present and Run methods here."
    if shims.count(marker) != 1:
        raise ValueError("Review the host shims")
    with tempfile.TemporaryDirectory(prefix="omega-handoff-") as temp:
        exe = Path(temp) / ("handoff.exe" if os.name == "nt" else "handoff")
        command = [args.compiler, "-std=c++17", "-O2", "-pthread", "-UNDEBUG",
                   "-I", CORES, "-x", "c++", "-", "-o", exe]
        subprocess.run(command, cwd=temp, input=shims.replace(marker, worker), text=True,
                       encoding="utf-8", check=True, timeout=60)
        subprocess.run([exe], cwd=temp, check=True, timeout=10)


if __name__ == "__main__":
    main()
