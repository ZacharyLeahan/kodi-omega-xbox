#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare macroblock entry paths, including XBE qpel, edge and weighting callbacks."""
import argparse
from collections import Counter
import csv
import hashlib
import os
from pathlib import Path
import random
import struct
import sys

import unicorn as uc
import unicorn.x86_const as x86

HERE = Path(__file__).resolve().parent
BASE = 0x6000000


def fixture(image, exe):
    from dispatch import u32
    data = exe.read_bytes()
    pos = u32(data, 60)
    cpu, n, _, _, _, opt, _ = struct.unpack_from("<HHIIIHH", data, pos+4)
    if (data[pos:pos+4] != b"PE\0\0" or cpu != 0x14c or u32(data, pos+24+28) != BASE):
        raise ValueError("Expected i386 fixture.exe at the model address")
    image.code["_fixture"] = BASE + u32(data, pos+24+16)
    u = image.engine
    for i in range(n):
        off = pos + 24 + opt + 40*i
        name = data[off:off+8].rstrip(b"\0")
        if name not in (b".text", b".rdata", b".data"):
            continue
        size, rva, length, raw = struct.unpack_from("<IIII", data, off+8)
        if size > 4*1024*1024 or rva > 0x400000:
            raise ValueError("Unexpected fixture section")
        addr, span = BASE+rva, (size+4095)&~4095
        u.mem_map(addr, span)
        if length:
            u.mem_write(addr, data[raw:raw+min(size,length)])
        if name == b".data":
            data_area = addr, span
        elif name == b".text":
            u.mem_protect(addr, span, uc.UC_PROT_READ | uc.UC_PROT_EXEC)
        else:
            u.mem_protect(addr, span, uc.UC_PROT_READ)
    return data_area


def scan(image, exe):
    from pixels import Trace
    class Meter(Trace):
        def block(self, engine, address, length, user):
            if address >= BASE:
                return
            if address in funcs:
                hits[funcs[address]] += 1
            super().block(engine, address, length, user)

    rng = random.Random(733)
    lo, span = fixture(image, exe)
    u = image.engine
    addr = image.call("fixture", 0, 0, 0)
    h, sl, qpel, chroma, dsp, vdsp, src, y, dst, scratch, edge, n = struct.unpack(
        "<12I", u.mem_read(addr, 48))
    if n != 1408*64 or min(h, sl, qpel, chroma, dsp, vdsp, src, y, dst, scratch, edge) < lo:
        raise ValueError("Unexpected context geometry")
    image.call("ff_h264qpel_init", qpel, 8)
    image.call("ff_h264chroma_init", chroma, 8)
    image.call("ff_h264dsp_init", dsp, 8, 1)
    image.call("ff_videodsp_init", vdsp, 8)
    refs = rng.randbytes(4*n)
    u.mem_write(src, refs)
    u.mem_write(y, rng.randbytes(n))
    u.mem_write(dst, rng.randbytes(n))
    initial = bytes(u.mem_read(lo, span))
    funcs = {image.code["_uv_"+op]:op for op in ("put", "avg")}
    hits = Counter()
    trace = Meter(image)
    for route, path in enumerate(("direct", "edge", "16x8", "complex")):
        print("Testing", path, flush=True)
        for d, direction in enumerate(("L0", "L1", "average", "weighted")):
            for p in range(64):
                work, calls = [], []
                for arm in ("base", "test"):
                    u.mem_write(lo, initial)
                    image.call("fixture", route, d, p)
                    hits.clear()
                    trace.executed.clear()
                    u.reg_write(x86.UC_X86_REG_FPTAG, 0xffff)
                    image.call(arm+"_ff_h264_hl_decode_mb", h, sl)
                    insn = resets = 0
                    for length, tags, mmx, emms in trace.executed:
                        if tags["unexpected"] or tags["x87"]:
                            raise ValueError((path, direction, p, tags))
                        insn += length
                        resets += len(emms)
                    work += [insn, resets]
                    calls.append((hits["put"], hits["avg"]))
                    result = hashlib.sha256(u.mem_read(y, n) + u.mem_read(dst, n)).hexdigest()
                    if arm == "base":
                        ref = result
                    if (result != ref or u.mem_read(src, 4*n) != refs or
                            u.reg_read(x86.UC_X86_REG_FPTAG) != 0xffff):
                        raise ValueError(("Full macroblock mismatch", path, direction, p, arm))
                want = (0, 0) if route else ((2, 0) if d == 3 else (1, int(d == 2)))
                if calls != [(0, 0), want]:
                    raise ValueError(("Wrong dispatch", path, direction, p, calls))
                yield (path, direction, p&7, p>>3, *work, *want)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("exe", type=Path)
    p.add_argument("xbe", type=Path)
    p.add_argument("fixture", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--dispatch", type=Path, default=HERE.parent/"dispatch")
    args = p.parse_args()
    sys.path.insert(0, str(args.dispatch.resolve(strict=True)))
    from dispatch import Xbox
    image = Xbox(args.exe, args.xbe, Path(os.environ["LLVM_BIN"])/"llvm-nm.exe")
    with args.output.open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(("path", "direction", "phase_x", "phase_y", "old_insn", "old_emms",
                    "new_insn", "new_emms", "uv_put", "uv_avg"))
        for row in scan(image, args.fixture):
            w.writerow(row)
    print("PASS 1,024 linked macroblock comparisons")
