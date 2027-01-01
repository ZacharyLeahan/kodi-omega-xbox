# SPDX-License-Identifier: GPL-2.0-or-later
"""Identify compiler inputs and reject cross-stage C++ ABI or trace leakage."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
from kernels import source, digest, code


def git_id(p):
    if not (p / ".git").exists():
        raise ValueError(f"Expected a local Git source root at {p}")
    return subprocess.check_output(["git", "-C", p, "rev-parse", "HEAD"], text=True).strip()


def text_id(p):
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def inputs(deps):
    values = {}
    for var, files in (
        ("XODK_SDK", ("lib/libxodk.a", "lib/sdl_opengl.o", "lib/libc.a", "lib/libc++.a",
                      "lib/libc++abi.a", "lib/libunwind.a", "lib/libclang_rt.builtins.a",
                      "bin/cxbe.exe", "bin/check_kernel_imports.py", "bin/compact_unwind_tables.py")),
        ("KODI_XBOX_XSSH_PREFIX", ("libkodi-xssh.a", "libssh2.h")),
        ("FFMPEG_PREFIX", ("lib/libavcodec.a", "lib/libavformat.a", "lib/libavutil.a", "lib/libswscale.a")),
    ):
        for rel in files:
            values[f"{var}/{rel}"] = digest(source(var) / rel)
    for rel in ("libavcodec/h264dsp.c", "libavcodec/h264dsp_template.c", "libavcodec/h264_mb.c",
                "libavcodec/h264_mb_template.c", "libavcodec/h264qpel_template.c",
                "libavcodec/h264chroma_template.c", "libavformat/seek.c"):
        values["FFMPEG_REF/" + rel] = text_id(source("FFMPEG_REF") / rel)
    for rel in ("libavcodec/avcodec.h", "libavcodec/packet.h", "libavformat/avformat.h",
                "libavformat/avio.h", "libavutil/frame.h", "libavutil/buffer.h"):
        values["FFMPEG_PREFIX/include/" + rel] = text_id(source("FFMPEG_PREFIX") / "include" / rel)
    for rel in ("clang.exe", "lld-link.exe", "llvm-objcopy.exe", "llvm-objdump.exe"):
        values["LLVM_BIN/" + rel] = digest(source("LLVM_BIN") / rel)
    values["NASM_EXE"] = digest(source("NASM_EXE"))
    values["XODK_SOURCE"] = git_id(source("XODK_SOURCE"))
    values["lwIP"] = git_id(source("XODK_SOURCE") / "third_party/lwip")
    # These four are intentionally patched in the offline cache. Revisions alone
    # cannot identify them. Include the changed files as line-ending-neutral hashes.
    extra = {
        "CROSSGUID": ("src/guid.cpp",), "TINYXML": ("tinyxml.cpp", "tinyxml.h"),
        "TINYXML2": ("tinyxml2.cpp",),
        "FMT": ("include/fmt/chrono.h", "include/fmt/ostream.h", "include/fmt/xchar.h"),
    }
    for dep, p in deps.items():
        if dep == "XBOX_PROJECTM":
            # Tarball, no Git metadata. Check the five patch inputs.
            files = ["src/libprojectM/" + name for name in ("projectM.cpp", "PipelineMerger.cpp",
                     "PipelineMerger.hpp", "Renderer/FBO.cpp", "Renderer/TextureManager.cpp")]
        else:
            values[dep] = git_id(p)
            files = ("CMakeLists.txt", *extra.get(dep, ()))
        for rel in files:
            values[f"{dep}/{rel}"] = text_id(p / rel)
    return values


def check(pins, actual):
    expected = json.loads(pins.read_text())
    bad = [k for k in sorted(actual) if k not in expected or actual[k] != expected[k]]
    if bad:
        raise ValueError("Input mismatch. Review and revalidate before changing the pin for " +
                         ", ".join(bad))


def objects(paths):
    return {"code/" + p.name: list(code(p)) for p in paths}


def audit(out, stage, paths, selector, disk, priority, measured=False):
    ninja = out / "o"
    graph = (ninja / "build.ninja").read_text()
    linked = graph.split("\nbuild xbmc: ", 1)[1].splitlines()[0].replace("$:", ":")
    before = linked.split(" | ", 1)[0].split()
    # Objects explicitly replace dispatch symbols from FFmpeg. They must all
    # precede the archives and appear exactly once in Ninja's explicit inputs.
    for p in paths:
        if before.count(p.as_posix()) != 1:
            raise ValueError(f"Unexpected link input {p}")
    selectors = [block.split(": ", 1)[0] for block in re.split(r"(?m)^build ", graph)[1:]
                 if re.search(r"(?m)^  DEFINES = [^\n]*-DOMEGA_YOUTUBE_TRACE\b", block)]
    count = 2 if selector else 0
    if len(selectors) != count or (count and
        sorted(x.split("/")[-1] for x in selectors) != ["XboxMP4.cpp.obj", "rpc.cpp.obj"]):
        raise ValueError(f"Unexpected YouTube trace consumers {selectors}")
    if re.search(r"(?m)^  DEFINES = [^\n]*-D(KODI_XEMU_RDRAND|KODI_YOUTUBE_HARDWARE_TEST|KODI_YOUTUBE_TRACE)\b", graph):
        raise ValueError("Unexpected diagnostic mode")
    # Validate the actual compiler dependencies. A plausible include search order
    # cannot prove that a quoted relative include found the patched header.
    http = ["filesystem/" + stem for stem in ("CurlFile", "FileFactory", "XboxHttpFile")]
    mp4 = ["application/Application", "cores/NXDKPlayer", "cores/XboxMpeg2", "cores/XboxMP4"]
    win = "windowing/xbox/WinSystemXboxGL"
    cpp = (stage / "xbmc/cores/XboxMP4.cpp").read_text()
    if cpp.count("XODK_RUNTIME_THREAD_PRIORITY_BELOW_NORMAL") != int(priority):
        raise ValueError("Unexpected MP4 decoder scheduling policy")
    report = {}
    for stem in http + mp4 + [win]:
        name = f"CMakeFiles/xbmc.dir/xbmc/{stem}.cpp.obj"
        raw = subprocess.check_output(["ninja", "-t", "deps", name], cwd=ninja, text=True)
        lines = raw.splitlines()
        if not lines or not lines[0].endswith("(VALID)"):
            raise ValueError(f"Missing dependency list for {name}")
        deps = [Path(s.strip()) for s in lines[1:] if s.strip()]
        meter = [p for p in deps if p.name.casefold() == "audit.h"]
        expected_meter = measured and stem in ("cores/NXDKPlayer", "cores/XboxMP4", win)
        if meter != ([stage / "Audit.h"] if expected_meter else []):
            raise ValueError(f"{stem}: unexpected audit dependency {meter}")
        if meter:
            report["Audit.h"] = text_id(meter[0])
        headers = []
        if stem in http:
            headers.append("filesystem/XboxHttpFile.h")
        elif stem in mp4:
            headers.extend(["cores/XboxMP4.h", "cores/XboxPlanarVideo.h"])
            if disk:
                headers.append("cores/DiskAhead.h")
        for header in [stem + ".cpp", *headers]:
            expected = stage / "xbmc" / header
            found = [p for p in deps if p.name.casefold() == expected.name.casefold()]
            if found != [expected]:
                raise ValueError(f"{stem}: expected {expected}, found {found}")
            report[header] = text_id(expected)
    return report
