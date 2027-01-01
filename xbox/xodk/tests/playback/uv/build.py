#!/usr/bin/env python3
# SPDX-License-Identifier: LGPL-2.1-or-later
"""Generate private paired U+V chroma from the validated Omega n9.1 PIII trial."""
from pathlib import Path
import argparse
import csv
import hashlib
import importlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SOURCE = {
    "configure.py": "837f87d6572954c37316c4b18ecdc52feefcad880b409ab41041fd382dc885f0",
    "prefetch/h264_mb.c": "9c2f3c12770bacde7c587ab1872610b162d7c913710849102a9012e1527466d2",
    "prefetch/h264_mb_template.c": "1e5a5ed67371fa2df08eca6c7b0dc1c33d7b18f5296d6e310237dedee1cb8a92",
    "chroma.py": "8555e3c20c15a8bb9c14e26f16673780058a99a4f478e16ec02ee17e579d351b",
}
CONTROL = {
    "refc.obj": "5f16e67a6de016a8fcd472980b908880e4f15dd86e900b51f1feb751b568bb84",
    "cache.o": "569f9ba8b9db7f57a108b9c189339871e200ad5f12c3295e4185913bacf0753d",
}


def checked(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Missing or duplicate anchor " + repr(old[:60]))
    return text.replace(old, new)


def both(code, add=""):
    # Keep one copy of coefficient setup. Each plane has an independent row
    # history. The EDX/EBX coefficients are read-only throughout. Do not
    # let compiler arithmetic or external calls observe dirty MMX state.
    cleanup = code[-1] == "emms"
    if cleanup:
        code = code[:-1]
    at = 0
    while code[at].split(" ")[0] in ("pxor", "pcmpeqb", "lea") or code[at].startswith("movq mm6,"):
        at += 1
    again = code[at:]
    if not cleanup and any(re.search(r"\bmm[0-7]\b", op) for op in code):
        raise ValueError("Missing MMX cleanup")
    if cleanup and "emms" in code:
        raise ValueError("Unexpected intermediate EMMS")
    switch = [".att_syntax prefix", "movl %[dv], %%edi", "movl %[av], %%esi", "movl $8, %%eax",
              ".intel_syntax noprefix"]
    part = [".intel_syntax noprefix", *code, *switch, *again]
    if cleanup:
        part += ["emms"]
    part += [".att_syntax prefix", ""]
    text = "\n".join(part).replace("_cc_k", "_omega_uv_k").replace("_ult_pw_", "_omega_uv_pw_")
    return f'''__asm__ volatile({json.dumps(text)}
        : "+&D"(d), "+&S"(a), "+&a"(h)
        : "c"(s){add}, [dv]"m"(dv), [av]"m"(av)
        : "memory", "cc", "mm0", "mm1", "mm2", "mm3", "mm4", "mm5", "mm6", "mm7",
          "xmm0", "xmm1", "xmm2", "xmm3"); return;'''


def constants():
    c = ["// SPDX-License-Identifier: LGPL-2.1-or-later",
         "// Derived from Omega chroma.py. Single MMX lifetime for matching U and V.",
         "#include <stdint.h>", "#include <stddef.h>"]
    for name, values in (("k", [*range(8), *range(8, 0, -1)]), ("pw_8", [8]), ("pw_32", [32])):
        words = ", ".join(str(x) for x in values for _ in range(4))
        c.append(f"static const uint16_t omega_uv_{name}[] __attribute__((aligned(32), used)) = {{{words}}};")
    return "\n".join(c) + "\n"


def make(chroma, avg):
    name = "avg" if avg else "put"
    text = f"""static __attribute__((noinline)) void uv_{name}(uint8_t *d, uint8_t *dv,
                  const uint8_t *a, const uint8_t *av, ptrdiff_t s, int x, int y)
{{
    int h = 8;
"""
    text += "    if (!(x|y)) {" + chroma.plain(avg) + "}\n"
    linear = checked(chroma.linear(avg, False), "a+=step;", "a+=step; av+=step;")
    text += "    if (!x || !y) { int step=x?1:s,w=x|y; if (w==4) {"
    text += chroma.linear(avg, True) + "}\n" + linear + "}\n"
    for hx, hy, check in ((True, True, "x==4 && y==4"), (True, False, "x==4"),
                          (False, True, "y==4")):
        text += "    if (" + check + ") {" + chroma.bilinear(avg, hx, hy, True) + "}\n"
    return text + chroma.bilinear(avg, False, False, True) + "\n}\n"


def gate(modes):
    text = """    // Only progressive simple 16x16 predictions on 8-bit 4:2:0.
    // The shared edge buffer must stay on FFmpeg's two separate calls.
    if (!pixel_shift && chroma_idc == 1 && square && height == 16 && !emu && !sl->is_complex) {
"""
    for mode in modes:
        text += f"""        if (chroma_op == h->h264chroma.{mode}_h264_chroma_pixels_tab[0]) {{
            uv_{mode}(dest_cb, dest_cr, src_cb, src_cr, sl->mb_uvlinesize, mx & 7, my & 7);
            return;
        }}
"""
    return text + "    }\n\n"


def text_bytes(obj):
    data = obj.read_bytes()
    machine, n = struct.unpack_from("<HH", data)
    if machine != 0x14c:
        raise ValueError("Expected i686 COFF")
    code = []
    for i in range(n):
        size, off, flags = struct.unpack_from("<II12xI", data, 36 + 40*i)
        if size and flags & 32:
            code.append(data[off:off+size])
    if len(code) != 1:
        raise ValueError("Unexpected code section count")
    return code[0]


def helper(tool, name, fn):
    code = text_bytes(Path(name))
    labels = {}
    for line in tool("llvm-nm", "-n", "--defined-only", name).splitlines():
        fields = line.split(maxsplit=2)
        if len(fields) == 3 and fields[1] in ("T", "t"):
            labels[fields[2]] = int(fields[0], 16)
    start = labels["_uv_" + fn]
    stop = min([len(code)] + [x for x in labels.values() if x > start])
    # Exclude alignment padding after the single common RET.
    asm = tool("llvm-objdump", "-d", "-j", ".text", "--no-show-raw-insn", name)
    exits = [int(x, 16) for x in re.findall(r"^\s*([a-f0-9]+):\s+ret[l]?\s*$", asm, re.M)
             if start <= int(x, 16) < stop]
    if len(exits) != 1 or code[exits[0]] != 0xc3:
        raise ValueError(("Check helper exit", name, fn, exits))
    stop = exits[0] + 1
    relocs = []
    for line in tool("llvm-objdump", "-r", "-j", ".text", name).splitlines():
        parts = line.split()
        if len(parts) != 3 or not parts[1].startswith("IMAGE_REL_I386_"):
            continue
        addr = int(parts[0], 16)
        if start <= addr < stop:
            if parts[1] != "IMAGE_REL_I386_DIR32" or not parts[2].startswith("_omega_uv_"):
                raise ValueError(("Unexpected helper relocation", line))
            relocs.append((addr - start, parts[2]))
    if not relocs:
        raise ValueError("No chroma coefficient relocations")
    return code[start:stop], relocs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial", type=Path, help="private Pentium III trial folder through fusion.py")
    p.add_argument("out", type=Path)
    opts = p.parse_args()
    work, out = opts.trial.resolve(strict=True), opts.out.resolve()
    if out.is_relative_to(work) or not __debug__:
        raise ValueError("Use a separate new folder and enable assertions")
    for f, expected in SOURCE.items():
        if hashlib.sha256((work / f).read_bytes().replace(b"\r\n", b"\n")).hexdigest() != expected:
            raise ValueError("Check the source " + f)
    for name, expected in CONTROL.items():
        if hashlib.sha256(text_bytes(work/name)).hexdigest() != expected:
            raise ValueError("Control code drift " + name)
    out.mkdir(parents=True, exist_ok=False)
    for f in ("configure.py", "chroma.py", "refc.obj", "cache.o"):
        shutil.copyfile(work / f, out / f)
    shutil.copyfile(HERE / "test.c", out / "test.c")
    shutil.copyfile(HERE / "macro.c", out / "macro.c")
    shutil.copyfile(work / "prefetch/h264_mb_template.c", out / "h264_mb_template.c")
    os.chdir(out)
    sys.path.insert(0, str(out))
    cfg = importlib.import_module("configure")
    chroma = importlib.import_module("chroma")
    chroma.asm = both
    common = constants()
    put = make(chroma, False)
    avg = make(chroma, True)
    (out / "paired.h").write_text(common + put + avg, newline="\n")
    original = (work / "prefetch/h264_mb.c").read_text()
    include = "static av_always_inline void mc_dir_part("
    target = "    if (emu) {\n        h->vdsp.emulated_edge_mc(sl->edge_emu_buffer, src_cb,"
    for tag, modes in (("put", ["put"]), ("both", ["put", "avg"])):
        helpers = common + put + (avg if "avg" in modes else "")
        text = checked(original, include, helpers + "\n" + include)
        text = checked(text, target, gate(modes) + target)
        src = tag + ".c"
        (out / src).write_text(text, newline="\n")
        cfg.compile(src, tag + ".o")

    def tool(name, *args):
        return subprocess.check_output([cfg.llvm / (name+".exe"), *args], text=True)

    def symbols(name):
        return {tuple(line.split()[-2:]) for line in tool("llvm-nm", "-g", name).splitlines() if line.strip()}

    baseline = symbols("cache.o")
    with (HERE/"report/code.csv").open() as f:
        pinned = {row["object"]:row["text_sha256"] for row in csv.DictReader(f)}
    results = []
    for name in ("cache.o", "put.o", "both.o"):
        obj = out / name
        exports = symbols(name)
        if exports != baseline:
            raise ValueError(("Unexpected symbols", exports ^ baseline))
        code = text_bytes(obj)
        rec = [name, len(code), hashlib.sha256(code).hexdigest(), hashlib.sha256(obj.read_bytes()).hexdigest()]
        if rec[2] != pinned[name]:
            raise ValueError(("Check the generated code", name, rec[2]))
        print(*rec)
        results.append(rec)
    cfg.compile("test.c", "test.obj", ["-fno-builtin", "-fno-strict-aliasing"])
    for fn in ("put", "avg"):
        tested = helper(tool, "test.obj", fn)
        for name in (("put.o", "both.o") if fn == "put" else ("both.o",)):
            if helper(tool, name, fn) != tested:
                raise ValueError(f"Test and target helper code mismatch in {name} {fn}")
        print("Matched", fn, len(tested[0]), "bytes,", len(tested[1]), "relocations")
    tool("lld-link", "/out:test.exe", "/entry:verify", "/machine:x86", "/nodefaultlib", "/debug:dwarf",
         "/subsystem:console", "/safeseh:no", "test.obj", "refc.obj")
    result = subprocess.run([out / "test.exe"], timeout=180).returncode
    if result != 19:
        raise ValueError(f"Failed paired chroma test {result}")
    for mode in ("put", "both"):
        tag = "macro-" + mode
        cfg.compile("macro.c", tag + ".obj", ["-fno-builtin", "-DHAS_AVG=" + str(int(mode=="both"))])
        tool("llvm-objcopy", "--redefine-sym", "_ff_h264_hl_decode_mb=_candidate_ff_h264_hl_decode_mb",
             mode + ".o", tag + ".o")
        if text_bytes(out/(tag+".o")) != text_bytes(out/(mode+".o")):
            raise ValueError("Unexpected change after renaming the entry point")
        tool("lld-link", "/out:" + tag + ".exe", "/entry:verify", "/machine:x86", "/nodefaultlib",
             "/subsystem:console", "/safeseh:no", tag + ".obj", "refc.obj", "cache.o", tag + ".o")
        result = subprocess.run([out / (tag + ".exe")], timeout=180).returncode
        if result != 19:
            raise ValueError(f"Failed {mode} macroblock test {result}")
        print("PASS", mode, "2048 macroblock path comparisons")
    cfg.compile("macro.c", "fixture.obj", ["-fno-builtin", "-DLINKED_MODEL"])
    tool("lld-link", "/out:fixture.exe", "/entry:fixture", "/machine:x86", "/nodefaultlib", "/fixed",
         "/subsystem:console", "/safeseh:no", "/base:0x6000000", "/debug:dwarf", "fixture.obj")
    with (out / "code.csv").open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["object", "text_bytes", "text_sha256", "object_sha256"])
        w.writerows(results)
    print("PASS 128 source layouts, all phases, both ops, guard regions, independent U/V, x87")


if __name__ == "__main__":
    main()
