# SPDX-License-Identifier: GPL-2.0-or-later
"""Verify the XODK Release HTTP factory and destructor layout before deployment."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import struct
import subprocess
import sys


FACTORY = "__ZN5XFILE12CFileFactory12CreateLoaderERK4CURL"
HTTP = "__ZN5XFILE13CXboxHttpFile"


def expect(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_at(stream, offset, size):
    expect(0 <= offset and 0 <= size <= 128 * 1024 * 1024, "invalid image range")
    stream.seek(offset)
    data = stream.read(size)
    expect(len(data) == size, "short image")
    return data


def read_values(stream, offset, fmt):
    fields = struct.Struct("<" + fmt)
    return fields.unpack(read_at(stream, offset, fields.size))


def check_text(exe, xbe):
    # Compare the actual .text bytes at the linked virtual address. The PE
    # carries symbols while the XBE normally comes from a stripped copy.
    with exe.open("rb") as pe:
        offset, = read_values(pe, 60, "I")
        magic, machine, count, optional_size = read_values(pe, offset, "4sHH12xH")
        expect(magic == b"PE\0\0" and machine == 0x14C and count <= 96, "expected i386 PE")
        kind, base = read_values(pe, offset + 24, "H26xI")
        expect(kind == 0x10B, "expected PE32")
        for i in range(count):
            position = offset + 24 + optional_size + i * 40
            name, size, rva, raw_size, start = read_values(pe, position, "8s4I")
            if name.rstrip(b"\0") == b".text":
                expect(0 < size <= raw_size, "unexpected PE code section")
                code = read_at(pe, start, size)
                break
        else:
            raise ValueError("missing PE .text")
    with xbe.open("rb") as image:
        expect(read_at(image, 0, 4) == b"XBEH", "expected XBE")
        origin, sections, table = read_values(image, 0x104, "I20xII")
        expect(0 < sections <= 96, "invalid XBE section count")
        for i in range(sections):
            flags, address, _, raw, length = read_values(image, table - origin + 56*i, "5I")
            if address == base + rva and flags & 4:
                expect(length >= size and read_at(image, raw, size) == code,
                       "XBE executable bytes differ from PE .text")
                return hashlib.sha256(code).hexdigest()
    raise ValueError("no XBE code section at the matching PE address")


def inspect(exe, objdump):
    names = [FACTORY, HTTP + "C2Ev", HTTP + "D2Ev", HTTP + "10DisconnectEv"]
    result = subprocess.run([objdump, "-d", "--no-show-raw-insn", "--x86-asm-syntax=intel",
                             "--disassemble-symbols=" + ",".join(names), str(exe.resolve())],
                            capture_output=True, text=True, errors="replace", check=True)
    sections = re.split(r"(?m)^[0-9a-f]+ <([^>]+)>:\s*\n", result.stdout)
    bodies = {name: " ".join(text.split()) for name, text in zip(sections[1::2], sections[2::2])}
    factory, ctor, dtor, disconnect = (bodies.get(name, "") for name in names)
    expect(factory and dtor, "missing symbols. Use the unstripped i386 XODK Release executable")

    # Match the allocation associated with the HTTP constructor, not just
    # another file type of the same size in CFileFactory::CreateLoader.
    matches = []
    for block in re.split(r"(?=\bpush 0x[0-9a-f]+ [0-9a-f]+: call 0x[0-9a-f]+ <__Znwj>)", factory):
        alloc = re.match(r"push (0x[0-9a-f]+) ", block)
        if not alloc:
            continue
        if re.search(r"call 0x[0-9a-f]+ <" + HTTP + r"C[12]Ev>", block):
            matches.append((int(alloc[1], 16), "read-ahead"))
        elif ("mov dword ptr [esi + 0x4], 0xffffffff" in block and
              "mov dword ptr [esi + 0x8], 0x50" in block):
            matches.append((int(alloc[1], 16), "plain"))
    expect(len(matches) == 1, "unknown or ambiguous HTTP factory code generation")
    allocated, layout = matches[0]
    # A diagnostic call in Disconnect prevents inlining. Require the direct
    # call from the destructor before using the helper as layout evidence.
    release = dtor
    if re.search(r"call 0x[0-9a-f]+ <" + HTTP + r"10DisconnectEv>", dtor):
        expect(disconnect, "missing implementation of Disconnect")
        release = disconnect
    unbuffered = False
    if re.search(HTTP + r"9ReadAheadD[12]Ev", release):
        required, implementation = 104, "read-ahead"
        expect(re.search(r"mov \w+, dword ptr \[(?:ecx|esi) \+ 0x4\]", release)
               and "[esi + 0xc]" in release,
               "unexpected read-ahead destructor offsets")
    elif ("[ecx + 0x4], 0x0" in release and "<__ZdlPv>" in release and
          "mov eax, dword ptr [esi + 0xc]" in release and "<_close>" in release and
          "[esi + 0xc], 0xffffffff" in release):
        # In the opt-out build ReadAhead is empty. Clang deletes it directly.
        # The socket remains at 0xc and the class still owns its pointer at 4.
        required, implementation = 104, "read-ahead"
        unbuffered = True
    else:
        required, implementation = 96, "plain"
        expect("[ecx + 0x4]" in dtor and "<_close>" in dtor and
               "[esi + 0x4], 0xffffffff" in dtor, "unknown plain destructor layout")
    description = f"factory={layout}/{allocated} implementation={implementation}/{required}"
    expect(allocated == required and layout == implementation, "ABI mismatch " + description)
    if layout == "read-ahead":
        expect("[esi + 0x4], 0x0" in ctor and "[esi + 0xc], 0xffffffff" in ctor,
               "unexpected read-ahead constructor offsets")
    if unbuffered:
        return description + " unbuffered", "unbuffered"
    return description, layout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exe", type=Path, help="unstripped PE used to produce the Xbox build")
    parser.add_argument("--xbe", type=Path, help="also verify this XBE has the same executable code")
    parser.add_argument("--objdump", default=os.getenv("LLVM_OBJDUMP", "llvm-objdump"))
    parser.add_argument("--expect", choices=("plain", "read-ahead", "unbuffered"), help="require a specific layout")
    args = parser.parse_args()
    try:
        if args.xbe:
            print("Matched PE/XBE .text SHA-256", check_text(args.exe, args.xbe))
        description, layout = inspect(args.exe, args.objdump)
        expect(not args.expect or args.expect == layout, f"expected {args.expect}, found {layout}")
        print("PASS", args.exe.name, description)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print("FAIL", args.exe.name, error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
