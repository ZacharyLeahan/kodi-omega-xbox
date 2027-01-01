# SPDX-License-Identifier: GPL-2.0-or-later
"""Optional privately rebuilt FFmpeg members. Never modify or repack the SDK or FFmpeg."""
from pathlib import Path
import os
import re
import shutil
import subprocess
from kernels import code, digest, source, py, run
from verify import check, text_id

MEMBERS = ("hpeldsp_init.o", "mpeg4videodec.o")


def part2(playback, out, pins):
    """Recreate both measured Part 2 members, in their original link order."""
    ff = source("FFMPEG_REF")
    codec = ff / "libavcodec"
    inputs = {
        "part2/hpeldsp_init.c": text_id(codec / "x86/hpeldsp_init.c"),
        "part2/mpeg4videodec.c": text_id(codec / "mpeg4videodec.c"),
        "part2/p3motion.h": text_id(playback / "motion/p3motion.h"),
        "part2/prefix.inc": text_id(playback / "vlc/prefix.inc"),
    }
    check(pins, inputs)
    out.mkdir()
    test = out / "motion-test.exe"
    run(os.environ.get("CC", "gcc"), "-std=c17", "-O3", "-mmmx", "-msse",
        playback / "motion/p3test.c", "-o", test, cwd=out)
    subprocess.run([test], cwd=out, check=True, timeout=90)
    py(playback / "vlc/build.py", ff, out / "vlc", "--variant", "vlc", cwd=out)
    py(playback / "motion/p3make.py", ff, out / "motion", cwd=out)
    vlc, both = out / "vlc/vlc.o", out / "motion/both.o"
    generated = {
        "part2/generated/hpeldsp_init.c": text_id(out / "motion/hpeldsp_init.c"),
        "part2/generated/short.c": text_id(out / "vlc/short.c"),
        "part2/vlc.o": digest(vlc),
        "part2/both.o": digest(both),
    }
    check(pins, generated)
    return [("mpeg4videodec.o", vlc, generated["part2/vlc.o"]),
            ("hpeldsp_init.o", both, generated["part2/both.o"])]


def prepare(directory, specs):
    llvm = source("LLVM_BIN")
    archive = source("FFMPEG_PREFIX") / "lib/libavcodec.a"

    def ar(*args):
        return subprocess.check_output([llvm / "llvm-ar.exe", args[0], archive, *args[1:]])

    def exports(obj):
        raw = subprocess.check_output([llvm / "llvm-nm.exe", "-g", "--defined-only", obj],
                                      text=True)
        return sorted(line.split()[-1] for line in raw.splitlines() if line.strip())

    files, record = [], {}
    for name, candidate, wanted in specs:
        if name not in MEMBERS or name in record:
            raise ValueError(f"Unsupported or duplicate libavcodec member: {name}")
        if not re.fullmatch("[a-fA-F0-9]{64}", wanted):
            raise ValueError("Supply the tested full SHA-256 for each replacement")
        if ar("t").decode().splitlines().count(name) != 1:
            raise ValueError(f"Expected exactly one member named {name}")
        directory.mkdir(exist_ok=True)
        ref = directory / ("reference-" + name)
        ref.write_bytes(ar("p", name))
        obj = directory / name
        shutil.copyfile(Path(candidate).resolve(strict=True), obj)
        if digest(obj) != wanted.lower():
            raise ValueError(f"Wrong {name} candidate digest")
        symbols = exports(obj)
        if not symbols or symbols != exports(ref):
            raise ValueError(f"Unexpected symbols for {name}")
        record[name] = {"reference": digest(ref), "input": digest(obj),
                        "code": code(obj), "exports": symbols}
        files.append(obj)
    return files, record
