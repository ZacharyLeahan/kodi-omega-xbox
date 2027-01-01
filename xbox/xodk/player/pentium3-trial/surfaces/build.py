# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the optional XODK adapter, or run the separate desktop AVBuffer check."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
XODK_REV = "95f3df3fa0dda94e9c685883062b5909cacb977c"
CGLM_REV = "144d1e7c29b3b0c6dede7917a0476cc95248559c"


def root(key):
    if not os.environ.get(key):
        raise SystemExit(f"Set {key} to the requested local input directory")
    path = Path(os.environ[key]).resolve(strict=True)
    if not path.is_dir():
        raise SystemExit(f"{key} must name a directory")
    return path


def checked_tree(path, revision):
    def git(*args):
        return subprocess.check_output(["git", "-C", path, *args], text=True).strip()
    if git("rev-parse", "HEAD") != revision or git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit(f"Expected clean {revision} at {path}")


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(out, upload=False):
    sdk, source = root("XODK_SDK"), root("XODK_SOURCE")
    cglm = (root("CGLM_ROOT") if os.environ.get("CGLM_ROOT") else source / "third_party/cglm")
    checked_tree(source, XODK_REV)
    checked_tree(cglm, CGLM_REV)
    lib = sdk / "lib/libxodk.a"
    tested = "53289d2e7bc3aced71d969d1be7cbb7740b08b1fca5da4409aa4cf0ac82450ed"
    if checksum(lib) != tested:
        raise SystemExit("Private adapter requires the tested XODK v0.1.16-BETA Windows library. Revalidate ABI before porting.")
    llvm = root("LLVM_BIN")
    def tool(name):
        return llvm / (name + (".exe" if os.name == "nt" else ""))
    flags = """
    --target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls
    -U__MINGW32__ -U__MINGW64__ -fms-extensions -ffunction-sections -fdata-sections
    -gdwarf-4 -nostdlibinc -nostdinc++ -DXODK=1 -D_XBOX=1 -std=gnu++23 -O2
    -gline-tables-only -DCGLM_ALL_UNALIGNED -DGL_GLEXT_PROTOTYPES
    """.split()
    for sub in ("include/stdlib/c++/v1", "include", "include/stdlib", "include/stdlib/c"):
        flags.extend(["-isystem", sdk / sub])
    if upload:
        # Build a replacement translation unit in the scratch directory.
        # The installed SDK and the source checkout are read-only inputs.
        src = source / "src/engines/opengl/texture/images.cpp"
        body = src.read_text()
        start = body.index("void StoreTexels(")
        row = body.index("        for (GLsizei row", start)
        generated = out / "images.cpp"
        if generated.resolve() == src.resolve():
            raise SystemExit("Use a separate output folder")
        generated.write_text(body[:row] + (HERE / "store.inc").read_text() + body[row:])
        obj = out / "texture.o"
        subprocess.run([tool("clang++"), *flags, "-I", source / "src", "-I", cglm / "include",
                        "-c", generated, "-o", obj], check=True, cwd=out)
        shutil.copyfile(HERE / "upload.cmake", out / "upload.cmake")
        print(f"Upload SHA-256 {checksum(obj)}")
        return
    obj = out / "bind.o"
    subprocess.run([tool("clang++"), *flags, "-I", source / "src", "-I", cglm / "include",
                    "-c", HERE / "bind.cpp", "-o", obj], check=True, cwd=out)
    symbols = subprocess.check_output([tool("llvm-nm"), "-g", obj], text=True)
    names = {row.split()[-1] for row in symbols.splitlines() if " T " in row}
    if not {"_XboxBindVideoPlanes", "_XboxVideoFence"} <= names:
        raise SystemExit("Missing adapter entry points")
    shutil.copyfile(HERE / "surface.cmake", out / "surface.cmake")
    print(f"Binder SHA-256 {checksum(obj)}\nXODK library SHA-256 {checksum(lib)}")


def host(out):
    ref = root("FFMPEG_REF")
    if not (ref / "config.h").is_file():
        raise SystemExit("FFMPEG_REF must be a configured FFmpeg n9.1 source directory")
    for path in ("graphics/gpu.hpp", "runtime/memory.hpp"):
        stub = out / "hoststub/xodk" / path
        stub.parent.mkdir(exist_ok=True, parents=True)
        stub.write_text("// GPU and memory are stubbed in host.cpp\n")
    def run(*args):
        subprocess.run(args, cwd=out, check=True, timeout=60)
    exe = out / ("host.exe" if os.name == "nt" else "host")
    run(os.environ.get("CC", "gcc"), "-std=gnu11", "-I", ref, "-I", ref / "compat/stdbit",
        "-DHAVE_AV_CONFIG_H", "-O2", "-c", ref / "libavutil/buffer.c", "-o", "hostbuffer.o")
    run(os.environ.get("CXX", "g++"), "-std=c++17", "-I", ref, "-I", "hoststub", "-O2",
        "-pthread", HERE / "host.cpp", "hostbuffer.o", "-o", exe)
    run(exe)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["host", "binder", "upload"])
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    directory = args.out.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    for var in ("TMP", "TEMP", "TMPDIR"):
        os.environ[var] = str(directory)
    if args.mode == "host":
        host(directory)
    else:
        build(directory, args.mode == "upload")
