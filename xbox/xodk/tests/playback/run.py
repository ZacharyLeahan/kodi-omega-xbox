#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Host regressions for the XODK MPEG picture queue and LAN reader."""

import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent


def extract(source, start, end, name):
    """Fail on moved/ambiguous boundaries rather than testing stale copies."""
    starts = list(re.finditer(start, source, re.MULTILINE))
    if len(starts) != 1:
        raise ValueError(f"Expected one {name} start, found {len(starts)}")
    first = starts[0].start()
    stop = re.compile(end, re.MULTILINE).search(source, starts[0].end())
    if not stop:
        raise ValueError(f"Missing end of {name}")
    return source[first:stop.start()]


def provider_source(path):
    source = path.read_text(encoding="utf-8")
    provider = extract(source, r"^\s*bool streamToQueue\b", r"^\s*bool useDecoderPlanes\b",
                       "MPEG picture provider")
    slots = extract(source, r"^#ifdef XODK\s+m->firstSlot\s*=\s*m->secondSlot\s*=",
                    r"^\s*if\s*\(started && Clock::now\(\) >= cacheUpdate\)",
                    "MPEG free slot search")
    template = (HERE / "provider.cpp.in").read_text(encoding="utf-8")
    return template.replace("// INSERT SLOT", slots).replace("// INSERT PROVIDER", provider)


def lan_source(path):
    source = path.read_text(encoding="utf-8")
    worker = extract(source, r"^struct CXboxHttpFile::ReadAhead\b",
                     r"^CXboxHttpFile::CXboxHttpFile\(", "LAN worker")
    return (HERE / "ring.cpp.in").read_text(encoding="utf-8").replace("// BODY", worker)


def fixtures(ffmpeg, temp):
    for name, size, fps, seconds, gop, b_frames, quant in [
        ("small", "320x180", 25, 3, 12, 2, 5),
        ("sd", "720x480", 25, 3, 12, 2, 5),
        ("hd", "1280x720", 25, 3, 12, 2, 5),
        ("interlaced", "720x480", 30, 5, 15, 2, 3),
        ("no-b", "1280x720", 24, 5, 48, 0, 7),
    ]:
        path = temp / (name + ".mpg")
        flags = ["-flags", "+ildct+ilme", "-alternate_scan", "1"] if name == "interlaced" else []
        subprocess.run([
            ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"testsrc2=size={size}:rate={fps}:duration={seconds}",
            "-c:v", "mpeg2video", "-g", str(gop), "-bf", str(b_frames), "-q:v", str(quant),
            *flags, "-f", "vob", path,
        ], check=True, timeout=90)
        yield path


def test(args, name, source, temp):
    cpp = temp / (name + ".cpp")
    cpp.write_text(source, encoding="utf-8")
    exe = temp / (name + (".exe" if os.name == "nt" else ""))
    compile_args = [args.cxx, "-std=gnu++20", "-O2", "-pthread", "-UNDEBUG", cpp]
    if name == "provider":
        video = args.port / "lib/xodk-video"
        compile_args.extend(["-I", video, "-I", args.port / "tests/playback/host"])
        compile_args.extend(sorted((video / "media/video").glob("*.cpp")))
    subprocess.run([*compile_args, "-o", exe], check=True, timeout=240)
    if name == "provider":
        subprocess.run([exe, *fixtures(args.ffmpeg, temp)], check=True, timeout=180)
    else:
        options = ["--skip-drip"] if args.skip_drip else []
        subprocess.run([exe, *options], check=True, timeout=40)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=Path, default=Path("xbox/port"))
    parser.add_argument("--provider-cpp", type=Path)
    parser.add_argument("--lan-cpp", type=Path)
    parser.add_argument("--only", choices=["provider", "lan", "both"], default="both")
    parser.add_argument("--cxx", default=os.environ.get("CXX", "c++"))
    parser.add_argument("--ffmpeg", default=os.environ.get("FFMPEG", "ffmpeg"))
    parser.add_argument("--skip-drip", action="store_true",
                        help="omit the short read followed by a stall for historical comparison")
    parser.add_argument("--check-extraction", action="store_true",
                        help="validate source boundaries without compiling or running anything")
    args = parser.parse_args()
    sources = {}
    if args.only != "lan":
        path = args.provider_cpp or args.port / "xbmc/cores/XboxMpeg2.cpp"
        sources["provider"] = provider_source(path)
    if args.only != "provider":
        path = args.lan_cpp or args.port / "xbmc/filesystem/XboxHttpFile.cpp"
        sources["lan"] = lan_source(path)
    if args.check_extraction:
        print("Extracted " + ", ".join(sources))
        return
    with tempfile.TemporaryDirectory(prefix="omega-playback-") as directory:
        for name, source in sources.items():
            test(args, name, source, Path(directory).resolve())


if __name__ == "__main__":
    main()
