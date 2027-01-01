#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Compare the statically preloaded section sizes of pinned playback images."""
import argparse
from pathlib import Path
import struct
from kernels import digest


def sections(path):
    # CXBE uses page-aligned sections. Count each section's virtual pages,
    # including zero fill, separately from its file bytes.
    data = path.read_bytes()
    if data[:4] != b"XBEH":
        raise ValueError("Expected an XBE")
    base, headers = struct.unpack_from("<II", data, 0x104)
    count, table = struct.unpack_from("<II", data, 0x11c)
    start = table - base
    if not (0 < count <= 96 and 0 <= start and start + 56 * count <= headers <= len(data)):
        raise ValueError("Unexpected section table")
    end = base
    sizes = {}
    for i in range(count):
        flags, addr, size, raw, length, ptr = struct.unpack_from("<6I", data, start + 56 * i)
        if (addr < end or addr % 4096 or size < length or raw + length > len(data)
                or not base <= ptr < base + headers):
            raise ValueError("Expected ordered, page-aligned CXBE sections")
        end = addr + size
        name = data[ptr - base:data.index(b"\0", ptr - base, headers)].decode("ascii")
        if name in sizes:
            raise ValueError("Duplicate section name")
        if flags & 2:  # XBEIMAGE_SECTION_PRELOAD
            sizes[name] = ((size + 4095) // 4096) * 4096
    if ".text" not in sizes or ".data" not in sizes:
        raise ValueError("Expected preloaded text and data")
    return sizes


def compare(control, measured):
    first, second = sections(control), sections(measured)
    if first.keys() != second.keys():
        raise ValueError("Different preloaded section sets")
    for path in (control, measured):
        print(digest(path), path)
    print("Bytes                     control    measured      change")
    for label, a, b in (("XBE file", control.stat().st_size, measured.stat().st_size),
                        *((k, first[k], second[k]) for k in first),
                        ("Preloaded sections", sum(first.values()), sum(second.values()))):
        print(f"{label:20s} {a:12d}{b:12d}{b - a:+12d}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("control", type=Path)
    parser.add_argument("measured", type=Path)
    args = parser.parse_args()
    compare(args.control, args.measured)
