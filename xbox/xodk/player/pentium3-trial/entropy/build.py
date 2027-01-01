# SPDX-License-Identifier: LGPL-2.1-or-later
"""Build and compare two optional XODK/Pentium III FFmpeg CABAC objects."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import struct
import subprocess
from specialize import fast_cache

HERE = Path(__file__).resolve().parent
FF = Path(os.environ["FFMPEG_REF"]).resolve()
SDK = Path(os.environ["XODK_SDK"]).resolve()
LLVM = Path(os.environ["LLVM_BIN"]).resolve()
SRC = FF / "libavcodec"
FLAGS = """
    --target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls
    -U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc -DXODK=1
    -D_XBOX=1 -D_ISOC11_SOURCE -D_FILE_OFFSET_BITS=64 -D_LARGEFILE_SOURCE
    -D_XOPEN_SOURCE=600 -std=c17 -U__STRICT_ANSI__ -fomit-frame-pointer
    -O3 -fno-math-errno -fno-signed-zeros -mstack-alignment=16 -gline-tables-only
    -DHAVE_AV_CONFIG_H -DBUILDING_avcodec
""".split()
for sub in ("include", "include/stdlib", "include/stdlib/c"):
    FLAGS.extend(["-isystem", SDK / sub])
FLAGS.extend(["-I", FF, "-I", SRC, "-I", FF / "compat/stdbit"])
ALIGN = "__attribute__((force_align_arg_pointer))"
SEVEN = ["-mno-stackrealign"]


def cc(source, dest, *extra):
    subprocess.run([LLVM / "clang.exe", *FLAGS, *extra, "-c", source, "-o", dest], check=True)


def verify():
    for line in (HERE / "sources.sha256").read_text().splitlines():
        digest, name = line.split()
        data = (FF / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Expected unmodified FFmpeg n9.1 {name}")


def seven(original):
    source = '''#include "config.h"
#undef HAVE_INLINE_ASM
#define HAVE_INLINE_ASM 1
#undef HAVE_X86_7REGS
#define HAVE_X86_7REGS 1
''' + original
    for function in ("void ff_h264_init_cabac_states(", "int ff_h264_decode_mb_cabac("):
        if source.count(function) != 1:
            raise ValueError(f"Unexpected definition of {function}")
        source = source.replace(function, ALIGN + "\n" + function)
    return source


def text_digest(path):
    data = Path(path).read_bytes()
    machine, count = struct.unpack_from("<HH", data)
    if machine != 0x14C:
        raise ValueError("Expected i386 COFF")
    for index in range(count):
        name, size, start = struct.unpack_from("<8s8xII", data, 20 + index * 40)
        if name.rstrip(b"\0") == b".text":
            return size, hashlib.sha256(data[start:start+size]).hexdigest()
    raise ValueError("Missing code section")


def symbols(obj):
    rows = subprocess.check_output([LLVM / "llvm-nm.exe", "-g", obj], text=True).splitlines()
    return sorted(tuple(row.split()[-2:]) for row in rows if ".refptr" not in row)


def harness(api, source, flags):
    # Extract the private helpers into two test translation units. The public
    # parser depends on the rest of libavcodec and is exercised on the console.
    core = source.split("int ff_h264_decode_mb_cabac(")[0].rstrip().removesuffix(ALIGN)
    path = Path(api + ".c")
    prefix = (f"#define API {api}\n#define ff_h264_decode_mb_cabac {api}_mb\n"
              f"#define ff_h264_init_cabac_states {api}_init\n")
    path.write_text(prefix + core + '\n#include "wrappers.h"\n')
    cc(path, api + ".o", *flags, "-fdata-sections", "-ffunction-sections")


def compare():
    subprocess.run([
        LLVM / "lld-link.exe", "/out:check.exe", "/entry:entry", "/nodefaultlib",
        "/machine:x86", "/subsystem:console", "/safeseh:no", "/opt:ref",
        "ref.o", "opt.o", "check.o", "tables.o"
    ], check=True)
    code = subprocess.run([Path("check.exe").resolve()], timeout=120).returncode
    if code != 19:
        raise RuntimeError(f"32-bit comparison failed with exit code {code}")


def build(variant, source, include):
    obj = variant + ".o"
    path = Path(variant + ".c")
    path.write_text(source)
    cc(path, obj, *SEVEN)
    if symbols("previous.o") != symbols(obj):
        raise ValueError(f"Unexpected external symbols for {variant}")
    harness("opt", source, SEVEN)
    compare()
    size, digest = text_digest(obj)
    print(variant, "PASS", size, "text bytes", digest, flush=True)
    cmake = '''if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  function(add_xbox_cabac)
    target_sources(xbmc PRIVATE "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/OBJECT")
  endfunction()
  cmake_language(DEFER CALL add_xbox_cabac)
endif()
'''
    Path(variant + ".cmake").write_text(include + cmake.replace("OBJECT", obj), newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-cmake", type=Path, help="optional non-CABAC kernels include")
    args = parser.parse_args()
    verify()
    work = args.out.resolve()
    if work == HERE or work in (FF, SRC):
        raise ValueError("Choose a separate output directory")
    prelude = ""
    if args.base_cmake:
        cmake = args.base_cmake.resolve()
        if any(tag in cmake.read_text() for tag in ("h264_cabac.o", "safe7.o", "fastcache.o")):
            raise ValueError("Base CMake file already selects a CABAC object")
        prelude = f'include("{cmake.as_posix()}")\n'
    work.mkdir(exist_ok=True, parents=True)
    os.chdir(work)
    for file in ("check.c", "wrappers.h", "cachecheck.h", "rows.h"):
        shutil.copyfile(HERE / file, file)
    original = (SRC / "h264_cabac.c").read_text()
    reference = '#include "config.h"\n#undef HAVE_INLINE_ASM\n#define HAVE_INLINE_ASM 1\n'
    Path("previous.c").write_text(reference + original)
    cc("previous.c", "previous.o")
    cc("check.c", "check.o", "-fno-builtin", "-mno-stack-arg-probe")
    cc(SRC / "cabac.c", "tables.o")
    harness("ref", original, [])
    aligned = seven(original)
    build("safe7", aligned, prelude)
    build("fastcache", fast_cache(SRC, aligned), prelude)
    print("Tested both candidate helpers. Generated isolated CMake includes in", work)


if __name__ == "__main__":
    main()
