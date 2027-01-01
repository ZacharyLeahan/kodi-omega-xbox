#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build optional XODK playback counters without editing the SDK or linking an app."""

import argparse
import hashlib
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import sys

sys.dont_write_bytecode = True
from generate import generate, generate_stream


def sections(data):
    """Return raw machine-code bytes for each nonempty i386 COFF code section."""
    if data[:2] != b"L\x01":
        raise SystemExit("Expected an i386 COFF archive member")
    chunks = []
    for index in range(struct.unpack_from("<H", data, 2)[0]):
        off = 20 + 40 * index
        if struct.unpack_from("<I", data, off + 36)[0] & 0x20:
            size, start = struct.unpack_from("<II", data, off + 16)
            if size:
                assert start and start + size <= len(data)
                chunks.append(data[start:start + size])
    if not chunks:
        raise SystemExit("No code found")
    return chunks


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def build(args, work, driver):
    suffix = ".exe" if os.name == "nt" else ""
    env = dict(os.environ, TEMP=str(work), TMP=str(work), TMPDIR=str(work))

    def run(tool, *params):
        return subprocess.check_output([str(args.llvm / (tool + suffix)), *map(str, params)],
                                       cwd=work, env=env, timeout=120)

    name = "sdl_audio.cpp" if driver else "SDL_audio.c"
    output = "audio-after.obj" if driver else "stream-after.obj"
    inc = args.prefix / "include"
    stdlib = inc / "stdlib"
    src = args.sdk / "src"
    backend = src / "engines/sdl3"
    sdl = args.sdl
    flags = ["--target=i686-pc-windows-gnu", "-march=pentium3", "-femulated-tls",
             "-fno-auto-import", "-U__MINGW32__", "-U__MINGW64__"]
    if driver:
        flags.extend(["-nostdinc++", "-isystem", stdlib / "c++/v1"])
    flags.extend(["-nostdlibinc", "-isystem", inc, "-I", src, "-isystem", src / "runtime/win32/include",
                  "-isystem", stdlib, "-isystem", stdlib / "c", "-DXODK=1", "-D_XBOX=1",
                  "-D_LIBCXXABI_DISABLE_VISIBILITY_ANNOTATIONS", "-D_LIBUNWIND_DISABLE_VISIBILITY_ANNOTATIONS",
                  "-O2", "-g", "-gdwarf-4", "-ffunction-sections", "-fdata-sections",
                  "-std=gnu++23" if driver else "-std=gnu17", "-I", backend, "-I", backend / "include",
                  "-I", sdl / "include", "-I", sdl / "src", "-DSDL_DISABLE_ALLOCA",
                  "-DSDL_DISABLE_ANALYZE_MACROS", "-Wno-microsoft-include"])
    if not driver:
        flags.extend(["-I", sdl / "src/audio"])
    for base, alias in [(args.sdk, "xodk-src"), (sdl, "SDL"), (args.prefix, "xodk"), (work, ".")]:
        flags.append("-ffile-prefix-map=" + str(base) + "=" + alias)
    old, changed = generate(args.sdk) if driver else generate_stream(sdl)
    stock = run("llvm-ar", "p", args.prefix / "lib/libxodk.a", name + ".o")
    released = sections(stock)
    (work / "stock.o").write_bytes(stock)
    original_symbols = set(run("llvm-nm", "--extern-only", "--format=just-symbols", "stock.o").splitlines())
    for label, text in [("baseline", old), ("instrumented", changed)]:
        (work / name).write_bytes(text.encode("utf-8"))
        run("clang++" if driver else "clang", *flags, "-c", name, "-o", label + ".o")
        obj = (work / (label + ".o")).read_bytes()
        if label == "baseline":
            if sections(obj) != released:
                raise SystemExit("Baseline code differs from libxodk.a for " + name +
                                 ". Verify SDK, SDL and compiler revisions.")
            print(name, len(released), "code sections matched", sha(b"".join(released)))
        else:
            symbols = set(run("llvm-nm", "--extern-only", "--format=just-symbols", label + ".o").splitlines())
            added = symbols - original_symbols
            if original_symbols - symbols or any(not s.startswith(b"_omega_") and s != b"__imp__KeTickCount" for s in added):
                raise SystemExit("Unexpected linkage change in " + name)
            if sum(s.startswith(b"_omega_") for s in added) != (11 if driver else 6):
                raise SystemExit("Unexpected number of Omega counters")
            print(output, "SHA-256", sha(obj))
            (work / output).write_bytes(obj)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", required=True, type=Path, help="XODK source checkout")
    parser.add_argument("--prefix", required=True, type=Path, help="XODK package with include/ and lib/")
    parser.add_argument("--sdl", type=Path, help="SDL source checkout, default SDK third_party/SDL")
    parser.add_argument("--llvm", required=True, type=Path, help="Matching LLVM bin directory")
    parser.add_argument("--out", required=True, type=Path, help="Output directory outside SDK and SDL trees")
    parser.add_argument("--driver-only", action="store_true", help="Omit the optional mixer object")
    args = parser.parse_args()
    args.sdl = args.sdl or args.sdk / "third_party/SDL"
    for name in ("sdk", "prefix", "sdl", "llvm", "out"):
        setattr(args, name, getattr(args, name).resolve())
    for src in (args.sdk, args.prefix, args.sdl, args.llvm):
        if src == args.out or src in args.out.parents:
            parser.error("Choose a separate output directory")
    with tempfile.TemporaryDirectory(prefix="omega-audio-") as tmp:
        work = Path(tmp).resolve()
        targets = [build(args, work, True)]
        if not args.driver_only:
            targets.append(build(args, work, False))
        args.out.mkdir(parents=True, exist_ok=True)
        for target in targets:
            (args.out / target).write_bytes((work / target).read_bytes())


if __name__ == "__main__":
    main()
