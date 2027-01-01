# SPDX-License-Identifier: GPL-2.0-or-later
"""Rebuild the tested assembler, verify code identities and run host oracle checks."""
import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys


def digest(p):
    with p.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def run(*args, cwd):
    env = os.environ.copy()
    if args[:2] == ("git", "apply") or args[0] == "cmake":
        # Ignore an outer repository's root and path prefix when applying
        # patches to isolated copies, including CMake's projectM patch.
        env["GIT_CEILING_DIRECTORIES"] = str(cwd.parent)
    subprocess.run(args, cwd=cwd, env=env, check=True)


def py(*args, cwd):
    run(sys.executable, "-B", *args, cwd=cwd)


def source(key):
    return Path(os.environ[key]).resolve(strict=True)


def trial(out, recipe, ring, lean=None):
    ref = source("FFMPEG_REF")
    if (ref / "RELEASE").read_text().strip() != "9.1":
        raise ValueError("Need unmodified FFmpeg n9.1 with the Xbox build configuration")
    # Create just the patched input files needed by the older DSP harness.
    # The original FFmpeg trees, their library archives and the SDK stay unchanged.
    patched = out / "patched"
    sub = patched / "libavcodec"
    sub.mkdir(parents=True)
    for f in ("h264dsp_template.c", "h264qpel_template.c", "h264chroma_template.c"):
        (sub / f).write_bytes((ref / "libavcodec" / f).read_bytes().replace(b"\r\n", b"\n"))
    run("git", "apply", "--no-index", recipe.parent / "pentium3-h264.patch", cwd=patched)
    os.environ["FFMPEG_PATCHED"] = str(patched)
    for p in recipe.iterdir():
        if p.is_file():
            shutil.copyfile(p, out / p.name)
    for part in ("build", "cache", "weight", "motion", "chroma", "fusion"):
        py(out / (part + ".py"), cwd=out)
    py(recipe / "entropy/build.py", "--out", out / "entropy-out", cwd=out)
    names = ["entropy-out/fastcache.o", "cache.o", "fusion.o", "fpel.o", "h264_qpel_8bit.o",
             "h264_chromamc.o", "weighted/h264dsp.o", "dsp.o", "h264_idct.o", "h264_deblock.o"]
    if ring:
        for mode in ("host", "binder"):
            py(recipe / "ring/build.py", mode, "--out", out / "ring", cwd=out)
        names.append("ring/bind.o")
    if lean:
        py(lean / "build.py", ref, out / "lean", cwd=out)
        names.append("lean/seek.o")
    return [out / name for name in names]


def code(path):
    data = path.read_bytes()
    cpu, sections = struct.unpack_from("<HH", data)
    if cpu != 0x14c:
        raise ValueError(f"Expected i386 COFF at {path}")
    body = bytearray()
    for i in range(sections):
        size, offset, flags = struct.unpack_from("<II12xI", data, 36 + 40*i)
        if flags & 0x20:  # IMAGE_SCN_CNT_CODE includes long .text$... names
            body += data[offset:offset+size]
    if not body:
        raise ValueError(f"Missing executable section in {path}")
    return (len(body), hashlib.sha256(body).hexdigest())
