#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compile the live local-seek helper against a small, fault-injectable MP4 index."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
CORES = HERE.parents[3] / "port/xbmc/cores"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", default=os.environ.get("CXX", "g++"))
    args = parser.parse_args()
    source = (CORES / "XboxMP4.cpp").read_text(encoding="utf-8")
    start = source.index("static unsigned DiskSeekReserve(")
    helper = source[start:source.index("\n}\n", start) + 3]
    shim = (HERE / "seek_reserve.cpp").read_text(encoding="utf-8")
    marker = "// Inject the production reserve helper here."
    if shim.count(marker) != 1:
        raise ValueError("Review the reserve shims")
    with tempfile.TemporaryDirectory(prefix="omega-reserve-") as temp:
        exe = Path(temp) / ("reserve.exe" if os.name == "nt" else "reserve")
        command = [args.compiler, "-std=c++17", "-O2", "-UNDEBUG",
                   "-x", "c++", "-", "-o", exe]
        subprocess.run(command, cwd=temp, input=shim.replace(marker, helper), text=True,
                       encoding="utf-8", check=True, timeout=60)
        subprocess.run([exe], cwd=temp, check=True, timeout=10)


if __name__ == "__main__":
    main()
