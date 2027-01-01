#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Generate and build a single-thread, read-only n9.1 MinGW x64 replay."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import sys
from slots import slots, CONTEXTS

HERE = Path(__file__).resolve().parent
MP4 = {"hpeldsp": "hdsp", "qpeldsp": "qdsp", "idctdsp": "idsp", "videodsp": "vdsp",
       "blockdsp": "bdsp", "h263dsp": "h263dsp", "mpeg4videodsp": "mdsp"}


def assemble(out):
    c = ["static void install(AVCodecContext *avctx) {"]
    asm = [".text"]
    names = []
    for codec, tables in (("h264", {g: v[1] for g, v in CONTEXTS.items() if v[1]}), ("mpeg4", MP4)):
        c += [f"if (avctx->codec_id == AV_CODEC_ID_{codec.upper()}) {{"]
        if codec == "h264":
            c.append("H264Context *h = avctx->priv_data;")
        else:
            c.append("Mpeg4DecContext *m = avctx->priv_data; MPVContext *h = &m->h.c;")
        for desc in slots(tables):
            i = len(names)
            g, field = desc["group"], desc["member"]
            hook = f"counter_{i}"
            ptr = "m" if g == "mpeg4videodsp" else "h"
            slot = f"{ptr}->{tables[g]}.{field}"
            names.append(f'"{codec},{g},{field}"')
            # Standalone assembly entries have the original function type. R10, R11
            # and flags are volatile on Microsoft x64. Integer arguments, stack,
            # nonvolatile registers and SIMD state pass through unchanged.
            c += [f"extern __typeof__(*{slot}) {hook};",
                  f"if ({slot} && {slot} != {hook}) {{",
                  f"    original[{i}] = (Raw){slot}; {slot} = {hook}; ++binds[{i}];", "}"]
            asm += [".p2align 4", f".globl {hook}", f"{hook}:",
                    f"incq hits+{8*i}(%rip)", "movl previous(%rip),%r10d",
                    f"movl ${i+1}, previous(%rip)", f"leaq pairs+{8*512*i}(%rip),%r11",
                    "incq (%r11,%r10,8)"]
            if g == "h264chroma":
                asm += ["movl 48(%rsp), %r10d", "shll $3, %r10d", "addl 40(%rsp), %r10d",
                        "cmpl $64, %r10d", "jae 9f", f"leaq frac+{8*64*i}(%rip),%r11",
                        "incq (%r11,%r10,8)", "jmp 8f", "9: incq bad_phase(%rip)", "8:"]
            if g == "h264dsp" and desc["op"] == "weight":
                asm += ["cmpl $0, 48(%rsp)", "jne 8f", "movl 40(%rsp),%r10d",
                        "bsfl %r10d,%r11d", "jz 8f", "cmpl %r9d,%r11d", "jne 8f",
                        "leal -1(%r10),%r11d", "testl %r10d,%r11d", "jnz 8f",
                        f"incq identity+{i*8}(%rip)", "8:"]
            # Record height only for callback signatures with an explicit height.
            if g in ("h264chroma", "hpeldsp") or (g == "h264dsp" and desc["op"]):
                reg = "%r8d" if desc["op"] == "weight" else "%r9d"
                asm += [f"movl {reg}, %r10d", "cmpl $16, %r10d", "ja 9f",
                        f"leaq heights+{8*17*i}(%rip),%r11", "incq (%r11,%r10,8)",
                        "jmp 8f", "9: incq bad_height(%rip)", "8:"]
            asm.append(f"jmp *original+{8*i}(%rip)")
        c.append("}")
    if len(names) >= 512:
        raise ValueError("Increase the counter arrays")
    c.append("}")
    c.append("static const char *const labels[]={" + ",\n".join(names) + "};")
    (out / "hooks.h").write_text("\n".join(c) + "\n", newline="\n")
    (out / "hooks.S").write_text("\n".join(asm) + "\n", newline="\n")


def build(host, out, vlc):
    os.environ.update(FFMPEG_HOST=str(host), MOVIE_TEST_OUT=str(out))
    # Reuse the isolated n9.1 Part 2 host recipe and its exact compile options.
    helper = runpy.run_path(str(vlc / "host.py"))
    helper["config"]()
    objs = []
    if "#define CONFIG_MPEG4_DECODER 1" not in (host / "config_components.h").read_text():
        for stem in [*helper["deps"], "mpeg4videodec"]:
            objs.append(helper["build_one"](stem))
    libs = [host / n / (n + ".a") for n in ("libavformat", "libavcodec", "libavutil")]
    subprocess.run([*helper["cc"], HERE / "replay.c", out / "hooks.S", *objs, *libs, "-lm",
                    "-latomic", "-lole32", "-luser32", "-lbcrypt", "-o", out / "meter.exe"],
                   check=True, cwd=out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("host", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--vlc", type=Path, default=HERE.parent / "vlc")
    a = p.parse_args()
    dst = a.out.resolve()
    dst.mkdir(parents=True, exist_ok=False)
    assemble(dst)
    build(a.host.resolve(strict=True), dst, a.vlc.resolve(strict=True))
