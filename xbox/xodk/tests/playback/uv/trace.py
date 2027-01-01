#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Count executed instructions and MMX cleanup, never use model time as Xbox time."""
import argparse
import csv
import os
from pathlib import Path
import random
import struct
import subprocess
import sys

import unicorn as uc
import unicorn.x86_const as x86

HERE = Path(__file__).resolve().parent


def load(exe, llvm):
    from dispatch import Xbox, RETURN, u32
    image = Xbox.__new__(Xbox)
    image.engine = u = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_32)
    u.ctl_set_cpu_model(x86.UC_CPU_X86_PENTIUM3)
    u.reg_write(x86.UC_X86_REG_CR4, u.reg_read(x86.UC_X86_REG_CR4) | 0x200)
    u.mem_map(RETURN, 0x100000)
    nm = subprocess.check_output([llvm / "llvm-nm.exe", "-n", exe], text=True)
    image.code = {}
    for line in nm.splitlines():
        fields = line.split(maxsplit=2)
        if len(fields) == 3 and fields[1] in ("T", "t"):
            image.code[fields[2]] = int(fields[0], 16)
    data = exe.read_bytes()
    pos = u32(data, 60)
    cpu, n, _, _, _, opt, _ = struct.unpack_from("<HHIIIHH", data, pos + 4)
    if data[pos:pos+4] != b"PE\0\0" or cpu != 0x14c:
        raise ValueError("Expected i386 test executable")
    base = u32(data, pos + 24 + 28)
    for i in range(n):
        offset = pos + 24 + opt + 40*i
        name = data[offset:offset+8].rstrip(b"\0")
        if name not in (b".text", b".rdata"):
            continue
        size, rva, _, raw = struct.unpack_from("<IIII", data, offset+8)
        addr = base + rva
        size_map = (size + 4095) & ~4095
        u.mem_map(addr, size_map)
        u.mem_write(addr, data[raw:raw+size])
        prot = uc.UC_PROT_READ
        if name == b".text":
            image.start = addr
            image.end = addr + size
            image.text = data[raw:raw+size]
            prot |= uc.UC_PROT_EXEC
        u.mem_protect(addr, size_map, prot)
    return image


def run(image):
    from pixels import Trace, SRC, DST, CENTER, STRIDE, chroma
    trace = Trace(image)
    u = image.engine
    rng = random.Random(733)
    plane = STRIDE * 32
    for op in ("put", "avg"):
        for p in range(64):
            x, y = p & 7, p >> 3
            for off in (0, 3):
                src, dst = rng.randbytes(2*plane), rng.randbytes(2*plane)
                ref = bytearray(dst)
                for start in (CENTER, CENTER+plane):
                    for j in range(8):
                        for i in range(8):
                            k = start + STRIDE*j + i
                            pred = chroma(src, k+off, x, y)
                            ref[k] = (pred + dst[k] + 1) >> 1 if op == "avg" else pred
                u.mem_write(SRC, src)
                u.mem_write(DST, dst)
                u.reg_write(x86.UC_X86_REG_FPTAG, 0xffff)
                # Clang's local fastcc allocation on both target and test.obj.
                u.reg_write(x86.UC_X86_REG_ECX, DST+CENTER)
                u.reg_write(x86.UC_X86_REG_EDX, DST+CENTER+plane)
                trace.executed.clear()
                image.call("uv_" + op, SRC+CENTER+off, SRC+CENTER+off+plane, STRIDE, x, y)
                if u.mem_read(DST, len(dst)) != ref or u.mem_read(SRC, len(src)) != src:
                    raise ValueError(("Two-plane mismatch", op, x, y, off))
                insn = emms = 0
                mm = clean = -1
                for n, tags, uses, resets in trace.executed:
                    if tags["unexpected"] or tags["x87"]:
                        raise ValueError(tags)
                    if uses:
                        mm = insn + uses[-1]
                    if resets:
                        emms += len(resets)
                        clean = insn + resets[-1]
                    insn += n
                if clean < mm or emms != int(mm >= 0) or u.reg_read(x86.UC_X86_REG_FPTAG) != 0xffff:
                    raise ValueError(("MMX state", op, x, y))
                yield (op, x, y, off), (insn, emms)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("exe", type=Path, help="test.exe from build.py or a matching PE with --xbe")
    p.add_argument("--xbe", type=Path, help="exercise the paired helpers in this linked Xbox image")
    p.add_argument("out", type=Path)
    p.add_argument("--dispatch", type=Path, default=HERE.parent / "dispatch")
    a = p.parse_args()
    sys.path.insert(0, str(a.dispatch.resolve(strict=True)))
    llvm = Path(os.environ["LLVM_BIN"])
    if a.xbe:
        from dispatch import Xbox
        image = Xbox(a.exe, a.xbe, llvm / "llvm-nm.exe")
    else:
        image = load(a.exe.resolve(strict=True), llvm)
    with (a.dispatch / "report/pixels.csv").open() as f:
        baseline = {(r["op"], int(r["x"]), int(r["y"]), int(r["misalign"])):
                    (2*int(r["instructions"]), 2*int(r["emms"])) for r in csv.DictReader(f)
                    if r["group"] == "h264chroma" and r["width"] == r["height"] == "8"}
    seen = set()
    with a.out.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("op", "x", "y", "misalign", "before", "after", "old_emms", "new_emms"))
        for key, (count, emms) in run(image):
            n, old = baseline[key]
            seen.add(key)
            w.writerow((*key, n, count, old, emms))
    if set(baseline) != seen or len(seen) != 256:
        raise ValueError("Incomplete phase coverage")
    print("PASS 256 paired traces, all pixels, guarded planes, MMX state")


if __name__ == "__main__":
    main()
