#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Build the Xbox Release playback objects beside the SDK and FFmpeg trees."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
PINS = json.loads((HERE / "pins.json").read_text())
LIBRARY = "53289d2e7bc3aced71d969d1be7cbb7740b08b1fca5da4409aa4cf0ac82450ed"
ARCHIVE = {
    "fastcache": "h264_cabac", "cache": "h264_mb", "denseescape": "mpeg4videodec",
    "hpeldsp_init": "x86/hpeldsp_init", "h264dsp": "h264dsp", "seek": "seek",
    "fusion": "x86/h264_qpel x86/h264chroma_init", "dsp": "x86/h264dsp_init",
}
ASSEMBLY = ("fpel", "h264_qpel_8bit", "h264_chromamc", "h264_idct", "h264_deblock")
TARGET = "--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls -U__MINGW32__ -U__MINGW64__".split()
CFLAGS = """
-U_WIN32 -UWIN32 -nostdlibinc -DXODK=1 -D_XBOX=1 -D_ISOC11_SOURCE
-D_FILE_OFFSET_BITS=64 -D_LARGEFILE_SOURCE -D_XOPEN_SOURCE=600 -std=c17
-U__STRICT_ANSI__ -fomit-frame-pointer -O3 -fno-math-errno -fno-signed-zeros
-mstack-alignment=16 -Wno-pointer-sign -Wno-switch -Wno-parentheses
-Werror=implicit-function-declaration -Werror=return-type
""".split()
CPPFLAGS = """
-fms-extensions -ffunction-sections -fdata-sections -gdwarf-4 -nostdlibinc
-nostdinc++ -DXODK=1 -D_XBOX=1 -std=gnu++23 -O2 -gline-tables-only
-DCGLM_ALL_UNALIGNED -DGL_GLEXT_PROTOTYPES
""".split()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def directory(key, default=None):
    arg = os.getenv(key) or default
    require(arg and Path(arg).is_dir(), f"Set {key} to a local directory, received {arg!r}")
    return Path(arg).resolve()


def tool(name):
    binary = os.getenv("NASM_EXE") if name == "nasm" else None
    if name != "nasm" and os.getenv("LLVM_BIN"):
        binary = str(directory("LLVM_BIN") / name)
    path = shutil.which(binary or name)
    require(path, f"Missing {binary or name}. Set LLVM_BIN and NASM_EXE or check PATH")
    return path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def lf(path):
    return path.read_bytes().replace(b"\r\n", b"\n")


def transform(source, patch):
    """Apply exact, zero-context, single-file diffs between pinned LF images."""
    lines = source.splitlines(keepends=True)
    delta = lf(patch).splitlines(keepends=True)
    rendered = []
    pos = 0
    i = 2
    while i < len(delta):
        match = re.fullmatch(rb"@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@\n", delta[i])
        require(match, f"Bad hunk at {patch}:{i+1}")
        start = int(match[1]) - (match[2] != b"0")
        require(pos <= start <= len(lines), f"Invalid hunk offset at {patch}:{i+1}")
        rendered.extend(lines[pos:start])
        pos = start
        i += 1
        while i < len(delta) and not delta[i].startswith(b"@@"):
            sign, data = delta[i][:1], delta[i][1:]
            if sign == b"-":
                require(pos < len(lines) and lines[pos] == data, f"Source mismatch at {patch}:{i+1}")
                pos += 1
            else:
                require(sign == b"+", f"Unsupported patch at {patch}:{i+1}")
                rendered.append(data)
            i += 1
    return b"".join(rendered + lines[pos:])


def sources(ff, legacy):
    generated = {}
    for name, spec in PINS["edits"].items():
        data = lf(ff / spec["file"])
        key = sha(data)
        require(key in spec["inputs"], f"Expected Xbox FFmpeg n9.1 {spec['file']}, got {key}")
        patch = spec["inputs"][key]
        result = transform(data, HERE / patch) if patch else data
        require(sha(result) == spec["after"], f"Unexpected patched file {name}")
        generated[name] = result
    for name in ("bind.cpp", "rows.h", "xbox_weight.h", "p3motion.h"):
        generated[name] = lf(HERE / name)
    for line in (HERE / "n4.4.sha256").read_text().splitlines():
        expected, name = line.split()
        data = lf(legacy / name)
        require(sha(data) == expected, f"Expected FFmpeg n4.4 {name}")
        generated["src/" + Path(name).name] = data
    generated["libavutil/x86/x86inc.asm"] = generated["src/x86inc.asm"]
    generated["libavutil/x86/x86util.asm"] = generated["src/x86util.asm"].replace(
        b"private_prefix ff", b"private_prefix ult")
    return generated


def verify_inputs(ff, prefix, sdk):
    require((ff / "RELEASE").read_text().strip() == "9.1", "Configure FFmpeg n9.1 with build-ffmpeg.sh")
    config = (ff / "config.h").read_text() + (ff / "config_components.h").read_text()
    asm = (ff / "config.asm").read_text()
    for value, options in [
        (1, "ARCH_X86_32 HAVE_MMX HAVE_MMXEXT HAVE_SSE HAVE_X86ASM CONFIG_H264_DECODER CONFIG_MPEG4_DECODER"),
        (0, "HAVE_ALIGNED_MALLOC HAVE_SSE2 HAVE_INLINE_ASM CONFIG_RUNTIME_CPUDETECT"),
    ]:
        for option in options.split():
            require(f"#define {option} {value}\n" in config, f"Expected {option}={value}. Use build-ffmpeg.sh")
            if option in ("ARCH_X86_32", "HAVE_MMXEXT", "HAVE_SSE", "HAVE_SSE2"):
                require(f"%define {option} {value}\n" in asm, f"Unexpected {option} in config.asm")
    require(sha((sdk / "lib/libxodk.a").read_bytes()) == LIBRARY,
            "XboxBindVideoPlanes requires the verified XODK v0.1.16-BETA Windows library")
    for name in ("libavutil/avconfig.h", "libavcodec/avcodec.h", "libavformat/avformat.h"):
        require(lf(prefix / "include" / name) == lf(ff / name), f"FFmpeg prefix mismatch for {name}")
    archive = tool("llvm-ar")
    objects = {}
    for target, names in ARCHIVE.items():
        lib = "libavformat" if target == "seek" else "libavcodec"
        objects[target] = []
        for member in names.split():
            obj = ff / lib / (member + ".o")
            installed = subprocess.check_output([archive, "p", prefix / "lib" / (lib + ".a"), obj.name])
            require(obj.read_bytes() == installed, f"Mismatch in {lib}/{member}.o. Reinstall from FFMPEG_REF")
            objects[target].append(obj)
    return objects


def code(body):
    machine, count = struct.unpack_from("<HH", body)
    require(machine == 0x14C, "Expected i386 COFF")
    instructions = bytearray()
    for i in range(count):
        size, pos, flags = struct.unpack_from("<II12xI", body, 36 + 40*i)
        if flags & 0x20:
            instructions.extend(body[pos:pos+size])
    require(instructions, "No code section in generated object")
    return sha(instructions)


def compile_all(out, ff, sdk, source, cglm):
    def run(*args):
        subprocess.run(args, cwd=out, check=True)
    run(sys.executable, "-B", HERE / "kernels.py")
    for file, expected in PINS["compiled"].items():
        require(sha(lf(out / file)) == expected, f"Unexpected generated {file}")
    for stem in ASSEMBLY:
        run(tool("nasm"), "--reproducible", "-f", "win32", "-I./", "-I"+ff.as_posix()+"/",
            "-P", ff / "config.asm", "-DPREFIX", "-DHAVE_CPUNOP=0",
            "src/"+stem+".asm", "-o", stem+".o")

    includes = []
    for sub in ("include", "include/stdlib", "include/stdlib/c"):
        includes.extend(["-isystem", sdk / sub])
    # Keep line tables usable in development and independent of checkout paths.
    debug = ["-fdebug-compilation-dir=."]
    for label, root in [("sdk", sdk), ("ffmpeg", ff), ("xodk", source), ("cglm", cglm), (".", out)]:
        for spelling in sorted({str(root), root.as_posix()}):
            debug.append(f"-ffile-prefix-map={spelling}={label}")
    common = [*TARGET, *CFLAGS, *includes, *debug, "-I", ff, "-I", ff / "compat/stdbit"]
    codec = [*common, "-I", ff / "libavcodec", "-DHAVE_AV_CONFIG_H"]
    h264 = [*codec, "-gline-tables-only", "-DBUILDING_avcodec"]
    avio = [*common, "-I", ff / "libavformat"]
    for name, unit, args in [
        ("fastcache", "fastcache", [*h264, "-mno-stackrealign"]),
        ("cache", "h264_mb", h264), ("fusion", "fusion", h264),
        ("denseescape", "denseescape", codec),
        ("hpeldsp_init", "hpeldsp_init", [*avio, "-I", ff / "libavcodec/x86", "-I", ff / "libavcodec"]),
        ("h264dsp", "h264dsp", h264), ("dsp", "dsp", h264), ("seek", "seek", avio),
    ]:
        run(tool("clang"), *args, "-c", unit+".c", "-o", name+".o")
    run(tool("clang++"), *TARGET, *CPPFLAGS, *debug, "-isystem", sdk / "include/stdlib/c++/v1",
        *includes, "-I", source / "src", "-I", cglm / "include", "-c", "bind.cpp", "-o", "bind.o")


def verify_output(out, originals):
    def exports(obj):
        return {symbol for symbol in subprocess.check_output([tool("llvm-nm"), "-g", "--defined-only",
                                           "--format=just-symbols", obj], text=True).split() if not symbol.startswith(".refptr.")}
    bad = []
    for name, expected in PINS["code"].items():
        data = (out / name).read_bytes()
        actual = code(data)
        if actual != expected:
            bad.append(f"{name}: {actual}, expected {expected}")
    require(not bad, "Untested machine code. Check LLVM and NASM versions.\n" + "\n".join(bad))
    for name, objects in originals.items():
        original = set().union(*(exports(obj) for obj in objects))
        current = exports(out / (name+".o"))
        if name in ("dsp", "fusion"):
            current = {symbol for symbol in current if not symbol.startswith("_ult_")}
        require(original == current, f"{name} changed exports {sorted(original ^ current)}")
    require({"_XboxBindVideoPlanes", "_XboxVideoFence"} <= exports(out / "bind.o"), "Missing GPU adapter")



def verify_headers(ff, sdk, source, cglm):
    """Reject private GL layout drift, including a dirty source checkout."""
    roots = {"ff": ff, "sdk": sdk, "source": source, "cglm": cglm}
    for line in (HERE / "headers.sha256").read_text().splitlines():
        expected, path = line.split()
        label, relative = path.split("/", 1)
        require(sha(lf(roots[label] / relative)) == expected,
                f"Unexpected {path}. Use the XODK, cglm and FFmpeg revisions in codecs/README.md")


def build_key(generated, originals, ff):
    """Key only target inputs. Include line-ending independent sources and actual tool versions."""
    key = {name: sha(data) for name, data in generated.items()}
    for filename in ("build.py", "kernels.py", "pins.json", "headers.sha256", "n4.4.sha256"):
        key[filename] = sha(lf(HERE / filename))
    for filename in ("config.h", "config_components.h", "config.asm"):
        key[filename] = sha(lf(ff / filename))
    for paths in originals.values():
        for obj in paths:
            key[obj.name] = sha(obj.read_bytes())
    for name in ("clang", "clang++", "nasm"):
        version = subprocess.check_output([tool(name), "--version"]).splitlines()[0]
        key[name] = sha(version)
    key["sdk"] = LIBRARY
    return sha(json.dumps(key, sort_keys=True).encode())[:24]


def inspect_pack(final):
    manifest = json.loads((final / "objects.json").read_text())
    require(set(manifest) == set(PINS["code"]), f"Invalid object list in {final}")
    for name, expected in PINS["code"].items():
        body = (final / name).read_bytes()
        require(sha(body) == manifest[name] and code(body) == expected,
                f"Corrupt object {final / name}. Use a fresh --out")


def publish(final, prefix):
    inspect_pack(final)
    cmake = ('set(OMEGA_CODEC_PREFIX [==[' + prefix.as_posix() + ']==])\n'
             'set(OMEGA_CODEC_BINDER TRUE)\nset(OMEGA_CODEC_OBJECTS\n')
    for name in PINS["code"]:
        cmake += "  [==[" + (final / name).as_posix() + "]==]\n"
    cmake += ")\n"
    target = final.parent / "objects.cmake"
    if not target.exists() or target.read_bytes() != cmake.encode():
        with tempfile.NamedTemporaryFile(dir=final.parent, delete=False) as f:
            f.write(cmake.encode())
        Path(f.name).replace(target)
    print(f"Verified {len(PINS['code'])} Xbox Release objects in {final}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--prefix", type=Path, required=True)
    parser.add_argument("--ffmpeg", type=Path, help="configured FFmpeg n9.1 source (FFMPEG_REF)")
    parser.add_argument("--legacy", type=Path, help="FFmpeg n4.4 source (FFMPEG_44)")
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    root = args.out.resolve()
    prefix = args.prefix.resolve(strict=True)
    sdk = directory("XODK_SDK")
    source = directory("XODK_SOURCE")
    cglm = directory("CGLM_ROOT", source / "third_party/cglm")
    ff = args.ffmpeg.resolve(strict=True) if args.ffmpeg else directory("FFMPEG_REF")
    legacy = args.legacy.resolve(strict=True) if args.legacy else directory("FFMPEG_44")
    for path in (prefix, sdk, source, cglm, ff, legacy, HERE):
        require(not root.is_relative_to(path), f"Choose --out outside {path}")
    for name in ("clang", "clang++", "llvm-nm", "nasm"):
        tool(name)
    generated = sources(ff, legacy)
    verify_headers(ff, sdk, source, cglm)
    originals = verify_inputs(ff, prefix, sdk)
    if args.check_only:
        print("Verified Release playback source inputs and archives")
        return
    root.mkdir(parents=True, exist_ok=True)
    final = root / build_key(generated, originals, ff)
    if final.exists():
        publish(final, prefix)
        return
    with tempfile.TemporaryDirectory(dir=root, prefix="stage-") as tmp:
        out = Path(tmp) / "pack"
        for name, data in generated.items():
            dest = out / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(data)
        compile_all(out, ff, sdk, source, cglm)
        verify_output(out, originals)
        files = {name: sha((out / name).read_bytes()) for name in PINS["code"]}
        (out / "objects.json").write_bytes((json.dumps(files, indent=2) + "\n").encode())
        try:
            out.rename(final)
        except OSError:
            if not final.exists():
                raise
    publish(final, prefix)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Xbox optimized playback: {exc}\nFor the stock FFmpeg build use -DKODI_XODK_OPTIMIZED_PLAYBACK=OFF.")
