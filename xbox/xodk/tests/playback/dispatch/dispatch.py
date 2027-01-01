#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Replay just the linked FFmpeg table initializers in an isolated Pentium III model."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import struct
import subprocess
from collections import defaultdict
import unicorn as uc
import unicorn.x86_const as x86
from slots import CONTEXTS, slots

HERE = Path(__file__).resolve().parent
ABI = json.loads((HERE / "abi.json").read_text())
RETURN = 0x4000000
DSP = 0x4002000
AVCTX = 0x4004000
STACK = 0x40ff00c


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write_csv(path, rows):
    rows = list(rows)
    with path.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def u32(data, pos=0):
    return struct.unpack_from("<I", data, pos)[0]


class Xbox:
    def __init__(self, exe, xbe, nm):
        self.engine = u = uc.Uc(uc.UC_ARCH_X86, uc.UC_MODE_32)
        u.ctl_set_cpu_model(x86.UC_CPU_X86_PENTIUM3)
        u.reg_write(x86.UC_X86_REG_CR4, u.reg_read(x86.UC_X86_REG_CR4) | 0x200)
        u.mem_map(RETURN, 0x100000)
        self.code = {}
        self.symbols = defaultdict(list)
        output = subprocess.check_output([nm, "--defined-only", "-n", exe], text=True)
        for line in output.splitlines():
            fields = line.split(maxsplit=2)
            if len(fields) == 3 and fields[1] in ("t", "T"):
                addr = int(fields[0], 16)
                self.code[fields[2]] = addr
                self.symbols[addr].append(fields[2])
        # Feed the guest actual XBE payloads. Require a matching symbolized PE.
        image = xbe.read_bytes()
        if image[:4] != b"XBEH":
            raise ValueError("Expected an XBE")
        base = u32(image, 0x104)
        n, table = struct.unpack_from("<II", image, 0x11c)
        if not (base == 0x10000 and 0 < n < 96):
            raise ValueError("Unexpected XBE layout")
        for i in range(n):
            flags, addr, size, raw, length, ptr = struct.unpack_from("<6I", image, table - base + i*56)
            if not (addr >= base and addr + size < RETURN and 0 <= length <= size
                    and raw + length <= len(image) and addr % 4096 == 0):
                raise ValueError("Invalid XBE section")
            name = image[ptr-base:image.index(b"\0", ptr-base)].decode()
            u.mem_map(addr, (size + 4095) & ~4095)
            u.mem_write(addr, image[raw:raw+length])
            if name == ".text":
                self.start = addr
                self.end = addr + size
            else:
                u.mem_protect(addr, (size + 4095) & ~4095, uc.UC_PROT_READ | uc.UC_PROT_WRITE)
        with exe.open("rb") as f:
            f.seek(u32(f.read(64), 60))
            header = f.read(24)
            cpu, n, _, _, _, opt, _ = struct.unpack_from("<HHIIIHH", header, 4)
            if header[:4] != b"PE\0\0" or cpu != 0x14c or u32(f.read(opt), 28) != base:
                raise ValueError("Expected matching i386 PE")
            for i in range(n):
                section = f.read(40)
                if section[:8].rstrip(b"\0") == b".text":
                    size, rva, _, off = struct.unpack_from("<4I", section, 8)
                    f.seek(off)
                    text = f.read(size)
                    if base + rva != self.start or u.mem_read(base + rva, size) != text:
                        raise ValueError("PE/XBE .text mismatch")
                    self.text = text
                    break
            else:
                raise ValueError("PE code not found")
        u.mem_protect(self.start, self.end - self.start, uc.UC_PROT_READ | uc.UC_PROT_EXEC)

    def call(self, name, *args):
        u = self.engine
        entry = self.code["_" + name]
        u.reg_write(x86.UC_X86_REG_ESP, STACK)
        u.mem_write(STACK, struct.pack("<" + ("I" * (1 + len(args))), RETURN, *args))
        try:
            u.emu_start(entry, RETURN, timeout=3000000, count=200000)
        except uc.UcError as e:
            raise RuntimeError(f"{name} failed at {u.reg_read(x86.UC_X86_REG_EIP):#x}") from e
        if u.reg_read(x86.UC_X86_REG_EIP) != RETURN or u.reg_read(x86.UC_X86_REG_ESP) != STACK + 4:
            raise ValueError("Unexpected exit " + name)
        return u.reg_read(x86.UC_X86_REG_EAX)

    def setup(self, group, kind):
        u = self.engine
        u.mem_write(DSP, bytes(4096))
        u.mem_write(AVCTX, bytes(4096))
        if group == "idctdsp":
            codec = ABI["AV_CODEC_ID_MPEG4"] if kind != "mpeg2" else ABI["AV_CODEC_ID_MPEG2VIDEO"]
            u.mem_write(AVCTX + ABI["codec_id"], struct.pack("<I", codec))
            u.mem_write(AVCTX + ABI["bits_per_raw_sample"], struct.pack("<I", 8))
            if kind == "xvid":
                u.mem_write(AVCTX + ABI["idct_algo"], struct.pack("<I", ABI["FF_IDCT_XVID"]))
        params = {"h264qpel": (8,), "h264chroma": (8,), "h264dsp": (8, 1),
                  "h264pred": (ABI["AV_CODEC_ID_H264"], 8, 1), "hpeldsp": (0,),
                  "videodsp": (8,), "idctdsp": (AVCTX,)}
        self.call(CONTEXTS[group][2], DSP, *params.get(group, ()))

    def tables(self):
        result = []
        for group in CONTEXTS:
            kinds = ("mpeg4", "mpeg2", "xvid") if group == "idctdsp" else ("",)
            for kind in kinds:
                self.setup(group, kind)
                for row in slots([group]):
                    addr = u32(self.engine.mem_read(DSP + row["offset"], 4))
                    if addr and addr not in self.symbols:
                        raise ValueError(f"Unknown target {addr:#x} for {row}")
                    names = self.symbols.get(addr, [])
                    result.append(dict(**row, variant=kind, address=hex(addr) if addr else "",
                                       selected="|".join(names)))
        return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("exe", type=Path)
    p.add_argument("xbe", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--nm", default="llvm-nm")
    a = p.parse_args()
    image = Xbox(a.exe, a.xbe, a.nm)
    flags = image.call("av_get_cpu_flags")
    print("Pentium III CPU flags", hex(flags))
    if flags & 0xb != 0xb or flags & 0x10:
        raise ValueError("Expected MMX, MMXEXT, SSE and no SSE2")
    rows = image.tables()
    a.out.mkdir(exist_ok=False, parents=True)
    write_csv(a.out / "dispatch.csv", rows)
    identity = dict(exe=sha(a.exe), xbe=sha(a.xbe), text=hashlib.sha256(image.text).hexdigest(),
                    flags=hex(flags), slots=len(rows), assigned=sum(bool(r["selected"]) for r in rows))
    (a.out / "identity.json").write_text(json.dumps(identity, indent=2) + "\n", newline="\n")
    print(identity)


if __name__ == "__main__":
    main()
