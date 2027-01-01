# SPDX-License-Identifier: GPL-2.0-or-later
"""Compile only the HTTP worker variant for an existing i686 XODK Release build."""
import argparse
import csv
import hashlib
import os
from pathlib import Path
import re
import shlex
import subprocess
from apply import install, MODES, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("stage", "ninja", "llvm", "out", "reference"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--mib", nargs="+", type=int, choices=(2, 12, 20), default=[2, 12, 20])
    parser.add_argument("--modes", nargs="+", choices=(*MODES, "control"), default=["control", *MODES])
    opts = parser.parse_args()
    stage = opts.stage.resolve()
    source = stage / "xbmc/filesystem/XboxHttpFile.cpp"
    header = source.with_suffix(".h")
    ninja = opts.ninja.read_text()
    block, = re.findall(r"(?ms)^build [^:\n]+/XboxHttpFile.cpp.obj: (CXX_COMPILER__xbmc[^\n]*_Release [^\n]+\n.*?)\n\n", ninja)
    old = Path(block.splitlines()[0].split(" || ")[0].split()[-1].replace("$:", ":"))
    assert old.is_file(), old
    flags = ["-I" + str(stage / "xbmc"), "-I" + str(stage), "-I" + str(old.parent)]
    for field in ("DEFINES", "INCLUDES", "FLAGS"):
        text = block.split("  " + field + " = ")[1].splitlines()[0]
        flags += shlex.split(text.replace("\\", "/") if field == "INCLUDES" else text)
    assert {"--target=i686-pc-windows-gnu", "-march=pentium3", "-DXODK=1", "-O2"} <= set(flags)
    assert not ({"-MF", "-MD", "-MMD"} & set(flags))
    out = opts.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    assert out.resolve() != header.resolve().parent
    (out / header.name).write_bytes(header.read_bytes())
    os.environ.update(TMP=str(out), TEMP=str(out), TMPDIR=str(out))

    def run(tool, *args):
        exe = opts.llvm.resolve() / (tool + (".exe" if os.name == "nt" else ""))
        return subprocess.check_output([exe, *args], cwd=out, text=True, errors="replace")

    def public(obj):
        lines = run("llvm-nm", "-g", "--defined-only", obj).splitlines()
        return {ln.split()[-1] for ln in lines if " T __ZN5XFILE13CXboxHttpFile" in ln and "9ReadAhead" not in ln}

    def imports(obj):
        return {ln.split()[-1] for ln in run("llvm-nm", "--undefined-only", obj).splitlines() if ln.strip()}

    def text_sections(obj):
        # Compare executable section bytes, ignoring symbols, timestamps, source paths and DWARF.
        import struct
        data = obj.read_bytes()
        assert data[:2] == b"\x4c\x01"
        sections = struct.unpack_from("<H", data, 2)[0]
        assert struct.unpack_from("<H", data, 16)[0] == 0
        code = []
        for i in range(sections):
            n, offset, mask = struct.unpack_from("<II12xI", data, 20 + i * 40 + 16)
            if mask & 0x20 and n:
                assert offset + n <= len(data)
                code.append(data[offset:offset+n])
        assert code
        return code
    reference = opts.reference.resolve()
    ref_defs = public(reference)
    ref_imports = imports(reference)
    assert len(ref_defs) >= 18
    print(run("clang++", "--version").splitlines()[0])
    rows = []
    for mode in opts.modes:
        for mb in opts.mib:
            name = f"{mode}{mb}"
            cpp, obj = out / (name + ".cpp"), out / (name + ".obj")
            payload = install(source.read_text(), header.read_text(), mode, mb)
            cpp.write_text(payload + "\nstatic_assert(sizeof(XFILE::CXboxHttpFile) == 104);\n",
                           encoding="utf-8", newline="\n")
            run("clang++", *flags, "-c", cpp, "-o", obj)
            assert public(obj) == ref_defs, f"HTTP public exports diverged: {obj}"
            sections = text_sections(obj)
            code = hashlib.sha256(b"".join(sections)).hexdigest()
            if name == "control2":
                assert sections == text_sections(reference), "control executable sections differ"
            added = sorted(imports(obj) - ref_imports)
            rows.append(dict(obj=obj.name, worker=mode, mib=mb, source=digest(payload),
                             sha256=hashlib.sha256(obj.read_bytes()).hexdigest(), text=code,
                             abi_bytes=104, public_symbols=len(ref_defs), extra_imports=" ".join(added)))
            print(name, code[:16], "imports", added, flush=True)
    with (out / "manifest.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
