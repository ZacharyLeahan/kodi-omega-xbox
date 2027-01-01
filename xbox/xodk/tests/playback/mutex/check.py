#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run a deterministic XODK mutex preemption regression on the host."""

import argparse
import hashlib
from pathlib import Path
import os
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
UNIT = Path("src/runtime/c/cxx_threads.cpp")
PATCH = HERE / "mutex-retry.patch"


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit("Unexpected source layout around " + repr(old[:45]))
    return text.replace(old, new, 1)


def variants(text):
    """Reconstruct either variant from the actual patch, without modifying the SDK."""
    lines = PATCH.read_text(encoding="utf-8").splitlines(keepends=True)
    if len([line for line in lines if line.startswith("@@")]) != 1:
        raise SystemExit("Expected one mutex hunk")
    if lines[0].strip() != "--- a/" + UNIT.as_posix() or lines[1].strip() != "+++ b/" + UNIT.as_posix():
        raise SystemExit("Unexpected patch target")
    old = "".join(line[1:] for line in lines[3:] if line[0] in " -")
    new = "".join(line[1:] for line in lines[3:] if line[0] in " +")
    if text.count(old) == 1 and new not in text:
        return text, replace_once(text, old, new)
    if text.count(new) == 1 and old not in text:
        return replace_once(text, new, old), text
    raise SystemExit("Neither known mutex variant found. Check the XODK revision.")


def extract(text, fixed):
    start = text.index("int __libcpp_mutex_lock(")
    methods = text[start:text.index("int __libcpp_mutex_destroy(", start)]
    # The mock queue supplies the first release. Inject a competitor only at
    # legal instruction boundaries. All held-bit changes use real SDK code.
    if not fixed:
        store = "        self->held = 1;\n"
        methods = replace_once(methods, store, "        Compete();\n" + store)
    else:
        retry = "    free = 0;\n"
        methods = replace_once(methods, retry, "    if (!afterRetry) Compete();\n" + retry)
        success = "        UnlockQueue(&self->queue);\n        return 0;"
        methods = replace_once(methods, success, "        if (afterRetry) Compete();\n" + success)
    return "\n".join(text.splitlines()[:2]) + "\n" + methods


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, required=True, help="XODK source root containing src/runtime")
    parser.add_argument("--cxx", required=True, help="Host GCC or Clang C++ driver, name or path")
    args = parser.parse_args()
    cxx = shutil.which(args.cxx)
    if not cxx:
        parser.error("Cannot find the specified host C++ compiler")
    source = args.sdk / UNIT
    if not source.is_file():
        parser.error("Use an XODK source checkout, not the binary SDK package")
    text = source.read_text(encoding="utf-8")
    print("Source SHA-256 (LF)", hashlib.sha256(text.encode()).hexdigest(), flush=True)
    with tempfile.TemporaryDirectory(prefix="xodk-mutex-") as tmp:
        work = Path(tmp).resolve()
        for i, code in enumerate(variants(text)):
            name = "mutex-after.inc" if i else "mutex-before.inc"
            (work / name).write_text(extract(code, bool(i)), encoding="utf-8")
        shutil.copyfile(HERE / "mutex-check.cpp", work / "test.cpp")
        exe = work / ("test.exe" if os.name == "nt" else "test")
        env = dict(os.environ, TEMP=str(work), TMPDIR=str(work), TMP=str(work))
        env["PATH"] = str(Path(cxx).absolute().parent) + os.pathsep + env.get("PATH", "")
        cmd = [str(Path(cxx).absolute()), "-std=c++17", "-Wall", "-Wextra",
               "-Werror", "-O2", "test.cpp", "-o", str(exe)]
        subprocess.run(cmd, cwd=work, env=env, check=True, timeout=90)
        subprocess.run([str(exe)], cwd=work, env=env, check=True, timeout=15)


if __name__ == "__main__":
    main()
