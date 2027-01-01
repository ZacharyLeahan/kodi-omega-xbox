# SPDX-License-Identifier: GPL-2.0-or-later
"""Opt-in counters for an otherwise ordinary Release. No SDK files changed."""
import os
import subprocess
from kernels import py, source


def instrument(stage, tests, ring):
    (stage / ".playback-scratch").touch(exist_ok=False)
    flags = ["--audio"] + (["--ring"] if ring else [])
    py(tests / "meter/observe.py", stage, *flags, cwd=stage)


def build(tests, out):
    out.mkdir()
    scan = tests / "scanout/build.py"
    for args in (["--test"], []):
        py(scan, *args, "--out", out / "scanout", cwd=out)
    sdk, src = source("XODK_SDK"), source("XODK_SOURCE")
    sdl = source("SDL_SOURCE") if os.environ.get("SDL_SOURCE") else src / "third_party/SDL"
    args = ["--sdk", src, "--sdl", sdl]
    audio = tests / "audio-observer"
    py(audio / "check.py", *args, "--cxx", os.environ.get("CXX", "g++"), cwd=out)
    py(audio / "build.py", *args, "--prefix", sdk, "--llvm", source("LLVM_BIN"),
       "--out", out / "audio", cwd=out)
    return [out / "scanout/interrupts.o", out / "audio/audio-after.obj", out / "audio/stream-after.obj"]


def inspect(exe, measured):
    symbols = subprocess.check_output(
        [source("LLVM_BIN") / "llvm-nm.exe", "--defined-only", "-g",
         "--format=just-symbols", exe], text=True).splitlines()
    markers = {"_omega_next_frame", "_omega_frame_vblank", "_omega_audio_watch",
               "_omega_audio_missing_frames", "_omega_underruns"}
    seen = sorted(markers.intersection(symbols))
    if seen != (sorted(markers) if measured else []):
        raise ValueError(f"Unexpected scanout and mixer symbols {seen}")
    return seen
