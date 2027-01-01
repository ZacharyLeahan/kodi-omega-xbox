# SPDX-License-Identifier: GPL-2.0-or-later
"""Classify actual linked FFmpeg callbacks. Follow direct calls and branches only."""
import argparse
import csv
import re
from pathlib import Path
from collections import Counter
import capstone as cs
from dispatch import Xbox, write_csv

MMXEXT = set("pavgb pavgw pextrw pinsrw pmaxsw pmaxub pminsw pminub pmovmskb pmulhuw psadbw pshufw maskmovq movntq".split())
XMM_SSE = set(("addps addss andnps andps cmpps cmpss comiss cvtpi2ps cvtps2pi cvtsi2ss cvtss2si "
               "cvttps2pi cvttss2si divps divss maxps maxss minps minss movaps movhlps movhps "
               "movlhps movlps movmskps movntps movss movups mulps mulss orps rcpps rcpss rsqrtps "
               "rsqrtss shufps sqrtps sqrtss subps subss ucomiss unpckhps unpcklps xorps").split())


def classify(assembly):
    mmx = set()
    sse = set()
    x87 = set()
    unexpected = set()
    for name, args in assembly:
        if name.startswith("prefetch") or name in ("sfence", "movntq", "maskmovq"):
            sse.add(name)
        if "xmm" in args:
            sse.add(name)
            if name not in XMM_SSE:
                unexpected.add(name)
        if re.search(r"\bmm\d\b", args):
            mmx.add(name)
        if name.startswith("f"):
            x87.add(name)
    return dict(mmx=int(bool(mmx)), mmxext=" ".join(sorted(mmx & MMXEXT)),
                sse=" ".join(sorted(sse)), x87=" ".join(sorted(x87)),
                unexpected=" ".join(sorted(unexpected)))


class Flow:
    def __init__(self, image):
        self.image = image
        self.md = cs.Cs(cs.CS_ARCH_X86, cs.CS_MODE_32)
        self.cache = {}

    def instruction(self, address):
        if address not in self.cache:
            pos = address - self.image.start
            if pos < 0 or pos >= len(self.image.text):
                raise ValueError(f"Address outside text at {address:#x}")
            code = self.image.text[pos:pos+15]
            self.cache[address] = next(self.md.disasm_lite(code, address))
        return self.cache[address]

    def walk(self, start):
        todo = [start]
        seen = {}
        helpers = set()
        unresolved = set()
        while todo:
            addr = todo.pop()
            while addr not in seen:
                if len(seen) > 30000:
                    raise ValueError(f"Unexpectedly large callback at {start:#x}")
                _, size, name, args = self.instruction(addr)
                seen[addr] = (name, args)
                # NASM x86inc can emit F3 C3, which Capstone names "repz ret".
                if name.split()[-1] in ("ret", "retf", "int3", "ud2"):
                    break
                if name == "call" or name.startswith(("j", "loop")):
                    if args.startswith("0x"):
                        target = int(args, 16)
                        labels = self.image.symbols.get(target, [])
                        if name == "call" or (name == "jmp" and labels):
                            helpers.update(x for x in labels if "." not in x)
                        if any(x in ("_memcpy", "_memmove", "_memset", "_abort", "_av_log") for x in labels):
                            unresolved.update(labels)
                        else:
                            todo.append(target)
                    else:
                        unresolved.add(f"{name} {args}")
                    if name == "jmp":
                        break
                addr += size
        sites = [hex(k) for k, (op, _) in sorted(seen.items()) if op == "emms"]
        return dict(instructions=len(seen), code_bytes=sum(self.instruction(k)[1] for k in seen),
                    **classify(seen.values()), emms_sites=" ".join(sites),
                    helpers="|".join(sorted(helpers)), boundaries="|".join(sorted(unresolved)))


def inventory(image):
    flow = Flow(image)
    for row in image.tables():
        if row["selected"]:
            yield dict(**row, **flow.walk(int(row["address"], 16)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("exe", type=Path)
    p.add_argument("xbe", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--nm", default="llvm-nm")
    args = p.parse_args()
    image = Xbox(args.exe, args.xbe, args.nm)
    if image.call("av_get_cpu_flags") != 0x100b:
        raise ValueError("Unexpected CPU mask")
    write_csv(args.out, inventory(image))
