# SPDX-License-Identifier: GPL-2.0-or-later
"""Isolated Xbox inputs from a single committed tree, including shared Omega files."""
from pathlib import Path
import os
import shutil
import subprocess
import sys

from kernels import run


def snapshot(repo, out, rev):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])

    commit = git("rev-parse", "--verify", "--end-of-options", rev + "^{commit}").decode().strip()
    short = git("rev-parse", "--short", commit).decode().strip()
    epoch = git("show", "-s", "--format=%ct", commit).decode().strip()
    os.environ["SOURCE_DATE_EPOCH"] = epoch
    files = set(git("show", commit + ":xbox/shared-files.txt").decode().splitlines())
    files.update(["xbox/shared-files.txt", "xbox/prepare.py", "xbox/tools/build_splash.py",
                  "media/splash.jpg", "media/Fonts/arial.ttf", "version.txt"])
    prefixes = ("xbox/port/", "xbox/language/", "xbox/skills/", "xbox/catalog/",
                "xbox/xodk/application/", "xbox/xodk/player/", "xbox/xodk/tests/playback/")
    ids = {}
    for entry in git("ls-tree", "-rz", commit).split(b"\0"):
        if not entry:
            continue
        info, raw = entry.split(b"\t", 1)
        p = raw.decode()
        if p not in files and not p.startswith(prefixes):
            continue
        mode, kind, oid = info.split()
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise ValueError(f"Unexpected file type at {p}")
        ids[p] = oid
    missing = files - ids.keys()
    if missing:
        raise ValueError(f"Missing tracked inputs {sorted(missing)}")
    # Stream only the relevant Git blobs. No checkout, index, build cache,
    # submodule, user edit or previously generated CMake object is touched.
    root = out / "tree"
    root.mkdir()
    listing = out / "blob-list"
    listing.write_bytes(b"\n".join(ids.values()) + b"\n")
    with listing.open("rb") as names, subprocess.Popen(
            ["git", "-C", repo, "cat-file", "--batch"], stdin=names,
            stdout=subprocess.PIPE) as blobs:
        stream = blobs.stdout
        for p, oid in ids.items():
            name, kind, size = stream.readline().split()
            path = root / p
            if name != oid or kind != b"blob" or not path.resolve().is_relative_to(root):
                raise ValueError(p)
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as dest:
                dest.write(stream.read(int(size)))
            if stream.read(1) != b"\n" or path.stat().st_size != int(size):
                raise ValueError(f"Incomplete snapshot at {p}")
        if blobs.wait():
            raise RuntimeError("Git snapshot failed")
    xbox = root / "xbox"
    stage = Path(subprocess.check_output([sys.executable, "-B", xbox / "prepare.py"],
                                         cwd=root, text=True).strip()).resolve(strict=True)
    if stage.parent != xbox / "build":
        raise ValueError("Expected a new private stage")
    # The stage is deliberately outside Git. Give it the selected commit
    # instead of the enclosing repository's HEAD if workspaces are nested.
    cmake = stage / "CMakeLists.txt"
    literal = "COMMAND git rev-parse --short HEAD"
    text = cmake.read_text()
    if text.count(literal) != 1:
        raise ValueError("Check how Omega embeds its Git revision")
    cmake.write_text(text.replace(literal, f'COMMAND "${{CMAKE_COMMAND}}" -E echo {short}'),
                     newline="\n")
    print("Staged", len(ids), "inputs at", commit, flush=True)
    return commit, xbox, stage


def apply(stage, xbox, ring, disk, cap, align, measured=False):
    tests = xbox / "xodk/tests/playback"
    for stem in ("queue-clean", "pace", "reserve", "coverage"):
        run("git", "apply", "--no-index", tests / (stem + ".patch"), cwd=stage)
    if ring:
        run(sys.executable, "-B", xbox / "xodk/player/pentium3-trial/ring/stage.py",
            stage, cwd=stage)
    if measured:
        import observer
        observer.instrument(stage, tests, ring)
    for flag, name in ((disk, "disk"), (cap, "cap")):
        if flag:
            run(sys.executable, "-B", tests / "readahead" / (name + ".py"),
                stage, "Release", cwd=stage)
    if align:
        run(sys.executable, "-B", tests / "readahead/align.py", stage, cwd=stage)

    def disk_test(original):
        # Quoted includes select a header beside the test first. Compile a
        # detached copy so the test exercises exactly the staged alignment mode.
        test = stage.parent / original.name
        exe = test.with_suffix(".exe")
        shutil.copyfile(original, test)
        run(os.environ.get("CXX", "g++"), "-std=c++17", "-O2", "-pthread",
            "-I", stage / "xbmc/cores", test, "-o", exe, cwd=stage)
        subprocess.run([exe], cwd=stage, check=True, timeout=90)

    if disk:
        disk_test(tests / "readahead/disk-test.cpp")
    if align:
        disk_test(Path(__file__).with_name("alignment.cpp"))


def schedule(stage, recipe, pace, priority):
    if not (pace or priority):
        return
    # apply.py deliberately checks for a private directory named stage*.
    # Isolate just these two inputs and keep the canonical stage layout for CMake.
    scratch = stage.parent / "stage-cadence"
    scratch.mkdir()
    names = ["xbmc/cores/XboxMP4.cpp", "xbmc/windowing/xbox/WinSystemXboxGL.cpp"]
    for name in names:
        (scratch / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(stage / name, scratch / name)
    if pace:
        exe = scratch / "timing.exe"
        run(os.environ.get("CXX", "g++"), "-std=c++17", "-O2", recipe / "check.cpp",
            "-o", exe, cwd=scratch)
        subprocess.run([exe], cwd=scratch, check=True, timeout=90)
        run(sys.executable, "-B", recipe / "apply.py", scratch, cwd=scratch)
    if priority:
        run(sys.executable, "-B", recipe / "prio.py", scratch, cwd=scratch)
    for name in names:
        if (stage / name).read_bytes() != (scratch / name).read_bytes():
            shutil.copyfile(scratch / name, stage / name)
