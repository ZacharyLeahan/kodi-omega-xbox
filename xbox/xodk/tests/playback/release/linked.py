# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare each selected kernel's actual i386 instructions in the linked Release PE.

Check code, symbol placement and non-relocated bytes only. The ABI check separately
ties the executable section of the symbolized image to the final XBE.
"""
from pathlib import Path
import argparse
import mmap
import struct


def sections(data, start):
    cpu, count, _, table, symbols, optional = struct.unpack_from("<HHIIIH", data, start)
    if cpu != 0x14c or not table or not symbols:
        raise ValueError("Need a symbolized i386 COFF object or PE")
    strings = table + 18 * symbols
    result = {}
    for i in range(count):
        header = start + 20 + optional + i * 40
        size, offset, reloc, nreloc, flags = struct.unpack_from("<III4xH2xI", data, header + 16)
        if size and flags & 0x20:
            result[i + 1] = (size, offset, reloc, nreloc, {})
    index = 0
    while index < symbols:
        name, value, section, storage, aux = struct.unpack_from(
            "<8sIh2xBB", data, table + 18 * index)
        index += 1 + aux
        if storage != 2 or section not in result:
            continue
        if name.startswith(b"\0\0\0\0"):
            pos = strings + struct.unpack_from("<I", name, 4)[0]
            name = data[pos:data.find(b"\0", pos)]
        result[section][-1][name.rstrip(b"\0")] = value
    return result.values()


def compare(pe, targets, path):
    data = path.read_bytes()
    checked = masked = symbols = 0
    for size, offset, reloc, nreloc, names in sections(data, 0):
        bases = {targets[key] - value for key, value in names.items() if key in targets}
        if len(bases) != 1:
            raise ValueError(f"{path.name}: missing or inconsistent linked code symbols")
        base, = bases
        original = bytearray(data[offset:offset+size])
        linked = bytearray(pe[base:base+size])
        if len(original) != size or len(linked) != size or nreloc == 0xffff:
            raise ValueError(f"{path.name}: unexpected code section")
        for i in range(nreloc):
            pos, kind = struct.unpack_from("<I4xH", data, reloc + i*10)
            if kind not in (6, 7, 20) or pos + 4 > size:  # DIR32, DIR32NB, REL32
                raise ValueError(f"{path.name}: unsupported i386 relocation {kind}")
            original[pos:pos+4] = linked[pos:pos+4] = bytes(4)
        if original != linked:
            raise ValueError(f"{path.name}: linked code differs outside relocations")
        checked += size - 4*nreloc
        masked += 4*nreloc
        symbols += len(names.keys() & targets.keys())
    if checked <= 0:
        raise ValueError(f"{path.name}: no linked code compared")
    return dict(checked=checked, relocated=masked, symbols=symbols)


def audit(exe, objects, pace=None):
    with exe.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as pe:
        start, = struct.unpack_from("<I", pe, 0x3c)
        if pe[start:start+4] != b"PE\0\0":
            raise ValueError("Expected PE image")
        targets = {}
        for _, offset, _, _, names in sections(pe, start + 4):
            for key, value in names.items():
                targets[key] = offset + value
        if pace is not None and (b"_OmegaBeforeVideoSwap" in targets) != pace:
            raise ValueError("Unexpected display scheduling hook")
        return {p.name: compare(pe, targets, p) for p in objects}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path)
    parser.add_argument("objects", nargs="+", type=Path)
    args = parser.parse_args()
    for key, values in audit(args.exe, args.objects).items():
        print(key, values)
