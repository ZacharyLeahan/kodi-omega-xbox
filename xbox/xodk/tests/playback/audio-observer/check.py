#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run host-only tests of the instrumented XODK driver and SDL mixer bodies."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
from generate import HERE, generate, generate_stream


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sdk", required=True, type=Path, help="XODK source root")
    ap.add_argument("--sdl", type=Path, help="SDL source root, default SDK third_party/SDL")
    ap.add_argument("--cxx", required=True, help="Host GCC or Clang C++20 driver")
    args = ap.parse_args()
    cxx = shutil.which(args.cxx)
    if not cxx:
        ap.error("C++ compiler not found")
    driver = generate(args.sdk)[1]
    mixer = generate_stream(args.sdl or args.sdk / "third_party/SDL")[1]
    # Extract the actual wait and write decisions, not just the counter getters.
    body = "\n".join(driver.splitlines()[:3]) + "\n"
    body += driver[driver.index("int PlayingChunk("):driver.index("void FreeDeviceData(")]
    body += driver[driver.index("bool WaitDevice("):driver.index("Uint8 *GetDeviceBuffer(")]
    body += driver[driver.index("bool PlayDevice("):driver.index("bool InitializeDriver(")]
    body += mixer[:mixer.index("*/") + 2] + "\n// Modified SDL playback path for the Omega host test.\n"
    body += mixer[mixer.index("bool SDL_PlaybackAudioThreadIterate("):mixer.index("void SDL_PlaybackAudioThreadShutdown(")]
    with tempfile.TemporaryDirectory(prefix="omega-audio-test-") as temp:
        work = Path(temp).resolve()
        (work / "playback.inc").write_text(body, encoding="utf-8")
        for name in ["counters.inc", "counters.h", "stream.inc", "stream.h", "check.cpp"]:
            shutil.copyfile(HERE / name, work / name)
        exe = work / ("check.exe" if os.name == "nt" else "check")
        env = dict(os.environ, TEMP=str(work), TMPDIR=str(work), TMP=str(work))
        env["PATH"] = str(Path(cxx).absolute().parent) + os.pathsep + env.get("PATH", "")
        subprocess.run([str(Path(cxx).absolute()), "-std=c++20", "-O2", "check.cpp", "-o", str(exe)],
                       cwd=work, env=env, check=True, timeout=90)
        subprocess.run([str(exe)], cwd=work, env=env, check=True, timeout=15)


if __name__ == "__main__":
    main()
