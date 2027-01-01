#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Trace linked Pentium III H.264 callbacks and compare every visible byte."""
import argparse
from collections import Counter
from pathlib import Path
import random
import re
import unicorn as uc
import unicorn.x86_const as x86
from dispatch import Xbox, write_csv, RETURN
from isa import Flow, classify

STRIDE = 96
CENTER = 4 * STRIDE + 16
SRC = RETURN + 0x10000
DST = RETURN + 0x20000
TAPS = (1, -5, 20, 20, -5, 1)


def clip(n):
    return min(255, max(n, 0))


def luma(s, k, x, y):
    def horiz(pos):
        return sum(c * s[pos + j - 2] for j, c in enumerate(TAPS))

    def axis(dx, dy):
        if dx % 4 == dy % 4 == 0:
            return s[k + (dx // 4) + (dy // 4) * STRIDE]
        if dy % 4 == 0:
            return clip((horiz(k + STRIDE * (dy // 4)) + 16) >> 5)
        if dx % 4 == 0:
            return clip((sum(c * s[k + (dx // 4) + (j-2)*STRIDE]
                             for j, c in enumerate(TAPS)) + 16) >> 5)
        return clip((sum(c * horiz(k + (j-2)*STRIDE)
                         for j, c in enumerate(TAPS)) + 512) >> 10)

    if x & 1 and y & 1:
        return (axis(2, 4 * (y == 3)) + axis(4 * (x == 3), 2) + 1) >> 1
    if x & 1:
        return (axis(x - 1, y) + axis(x + 1, y) + 1) >> 1
    if y & 1:
        return (axis(x, y - 1) + axis(x, y + 1) + 1) >> 1
    return axis(x, y)


def chroma(s, k, x, y):
    return ((8-x)*(8-y)*s[k] + x*(8-y)*s[k+1] +
            (8-x)*y*s[k+STRIDE] + x*y*s[k+STRIDE+1] + 32) >> 6


class Trace:
    def __init__(self, image):
        self.image = image
        self.flow = Flow(image)
        self.blocks = {}
        self.executed = []
        image.engine.hook_add(uc.UC_HOOK_BLOCK, self.block)

    def block(self, engine, address, length, user):
        if address == RETURN:
            return
        key = address, length
        if key not in self.blocks:
            code = []
            p = address
            while p < address + length:
                _, size, name, args = self.flow.instruction(p)
                p += size
                code.append((name, args))
            tags = classify(code)
            mmx = [i for i, (_, args) in enumerate(code) if re.search(r"\bmm\d\b", args)]
            emms = [i for i, (op, _) in enumerate(code) if op == "emms"]
            self.blocks[key] = (len(code), tags, mmx, emms)
        self.executed.append(self.blocks[key])

    def one(self, row, src, dest, x, y, height, misalign):
        width = row["width"]
        fn = row["selected"]
        mc = row["group"] == "h264chroma"
        reference = chroma if mc else luma
        expected = bytearray(dest)
        for j in range(height):
            for i in range(width):
                k = CENTER + j * STRIDE + i
                p = reference(src, k + misalign, x, y)
                expected[k] = (dest[k] + p + 1) >> 1 if row["op"] == "avg" else p
        u = self.image.engine
        u.mem_write(SRC, src)
        u.mem_write(DST, dest)
        u.reg_write(x86.UC_X86_REG_FPTAG, 0xffff)
        self.executed.clear()
        extra = (height, x, y) if mc else ()
        self.image.call(fn[1:], DST + CENTER, SRC + CENTER + misalign, STRIDE, *extra)
        if u.mem_read(SRC, len(src)) != src or u.mem_read(DST, len(dest)) != expected:
            actual = u.mem_read(DST, len(dest))
            diff = [(i, a, b) for i, (a, b) in enumerate(zip(actual, expected)) if a != b]
            raise ValueError(f"{fn} {x} {y} h={height} offset={misalign} wrong output {diff[:3]}")
        count = transitions = 0
        last_mmx = last_emms = -1
        for length, tags, mmx, emms in self.executed:
            if tags["x87"] or tags["unexpected"]:
                raise ValueError((fn, tags))
            if mmx:
                last_mmx = count + mmx[-1]
            if emms:
                transitions += len(emms)
                last_emms = count + emms[-1]
            count += length
        if last_emms < last_mmx:
            raise ValueError("Missing MMX cleanup " + fn)
        return dict(group=row["group"], op=row["op"], width=width, height=height, x=x, y=y,
                    misalign=misalign, instructions=count, uses_mmx=int(last_mmx >= 0),
                    emms=transitions, tag=hex(u.reg_read(x86.UC_X86_REG_FPTAG)))


def run(image):
    rows = image.tables()
    trial = Trace(image)
    rng = random.Random(733)
    for r in rows:
        if not r["selected"]:
            continue
        if r["group"] == "h264qpel":
            cases = [(r["x"], r["y"], r["width"])]
        elif r["group"] == "h264chroma":
            heights = {8: (4, 8), 4: (2, 4, 8), 2: (2, 4)}
            cases = [(x, y, h) for h in heights[r["width"]] for y in range(8) for x in range(8)]
        else:
            continue
        for x, y, h in cases:
            for off in (0, 3):
                src = rng.randbytes(STRIDE * 32)
                dest = rng.randbytes(len(src))
                result = trial.one(r, src, dest, x, y, h, off)
                yield result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("exe", type=Path)
    p.add_argument("xbe", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--nm", default="llvm-nm")
    a = p.parse_args()
    image = Xbox(a.exe, a.xbe, a.nm)
    if image.call("av_get_cpu_flags") != 0x100b:
        raise ValueError("Unexpected CPU mask")
    rows = list(run(image))
    print(Counter((row["uses_mmx"], row["emms"], row["tag"]) for row in rows))
    write_csv(a.out, rows)
