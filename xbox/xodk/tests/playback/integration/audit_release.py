#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Verify a clean ordinary Release including the actual PE and XBE. No deployment."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
XODK = HERE.parents[2]
sys.path[:0] = [str(HERE.parent / "release"), str(XODK / "application"),
                str(HERE.parent / "lan"), str(HERE.parent / "lan/checksum")]
import linked
import kernels
import check_release_lan
import inspect_pe
import verify_http_abi


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require(test, message):
    if not test:
        raise ValueError(message)


def single(root, pattern):
    matches = list(root.rglob(pattern))
    require(len(matches) == 1, f"Need one {pattern} in a fresh build")
    return matches[0]


def audit_handoff(pe, objdump, cache):
    """Inspect the linked XODK 0.1.16-BETA producer, not just the CMake option."""
    nm = re.search(r"(?m)^CMAKE_NM:FILEPATH=(.+)$", cache)
    require(nm, "Missing llvm-nm")
    symbols = subprocess.check_output([nm[1], pe], text=True, errors="replace")
    require("omega_nic_snapshot" not in symbols, "Network diagnostic linked")
    submit = "__ZN4xodk7network3nic21SubmitTransmitBuffersEPKNS1_14TransmitBufferEj"
    code = subprocess.check_output([objdump, "-d", "--disassemble-symbols=" + submit,
                                    "--x86-asm-syntax=intel", "--no-show-raw-insn", pe],
                                   text=True, errors="replace")

    def call(name):
        entry = re.findall(r"(?m)^([0-9a-fA-F]+) R __imp_" + re.escape(name) + "$", symbols)
        require(len(entry) == 1, "Unexpected kernel import " + name)
        return "call dword ptr [" + hex(int(entry[0], 16)) + "]"

    # Pinned compiler output. Reinspect on toolchain changes. No call or
    # blocking operation between raising IRQL and restoring the caller.
    instructions = [" ".join(line.split()[1:]) for line in code.splitlines()
                    if re.match(r"^\s*[0-9a-f]+:", line)]
    enter = call("_KeRaiseIrqlToDpcLevel@0")
    leave = call("@KfLowerIrql@4")
    require(instructions.count(enter) == instructions.count(leave) == 1,
            "Missing or duplicate NIC guard")
    body = instructions[instructions.index(enter) + 1:instructions.index(leave)]
    patterns = [r"lock", r"add dword ptr \[0x[0-9a-f]+\], e\w+", r"mov e\w+, dword ptr \[0x[0-9a-f]+\]",
                r"or word ptr \[e\w+ \+ 8\*e\w+ \+ 0x6\], 0x8000",
                r"mov dword ptr \[-0x10ffebc\], 0x1", r"mov ecx, eax"]
    require(len(body) == len(patterns) and all(re.fullmatch(p, insn) for p, insn in zip(patterns, body)),
            f"Review TX publication code {body}")
    print("PASS: TX pending, VALID and NIC kick enclosed by DPC exclusion")
    return body


def audit(root, objdump):
    cache = (root / "CMakeCache.txt").read_text()
    for key, value in [("CMAKE_BUILD_TYPE", "Release"), ("KODI_XODK_OPTIMIZED_PLAYBACK", "ON"),
                       ("KODI_XEMU_RDRAND", "OFF"), ("KODI_XODK_TX_HANDOFF", "ON")]:
        require(re.search(rf"(?m)^{key}:\w+={value}$", cache), f"Review {key}")
    for key in ("KODI_YOUTUBE_TRACE", "KODI_YOUTUBE_HARDWARE_TEST", "KODI_XBOX_STARTUP_DIAGNOSTICS"):
        require(not re.search(rf"(?m)^{key}:\w+=(ON|YES|TRUE|1)$", cache, re.I), key)
    pe = root / "omega.exe"
    xbe = root / "xiso/default.xbe"
    data = xbe.read_bytes().lower()
    for token in (b"yt-res.log", b"yt-stream.log", b"life.log", b"screen.bin",
                  b"boot.utc", b"xclip", b"h264.bin", b"twindow=", b"tearly=", b"network.txt"):
        require(token not in data, f"Unexpected diagnostic marker {token!r}")
    subprocess.run([sys.executable, "-B", verify_http_abi.__file__, pe, "--xbe", xbe,
                    "--objdump", objdump, "--expect", "read-ahead"], check=True)
    manifest = (root / "omega-codecs/objects.cmake").read_text()
    objects = [Path(s) for s in re.findall(r"\[==\[(.+?\.o)\]==\]", manifest)]
    pins = json.loads((XODK / "player/codecs/pins.json").read_text())["code"]
    require(len(objects) == 14 and [o.name for o in objects] == list(pins), "Wrong kernel order")
    for obj in objects:
        require(kernels.code(obj)[1] == pins[obj.name], f"Wrong code in {obj.name}")
    handoff = audit_handoff(pe, objdump, cache)
    checked = linked.audit(pe, objects, pace=True)
    tree = root / "CMakeFiles"
    http = single(tree, "XboxHttpFile.cpp.obj")
    checksum = single(tree, "inet_chksum.c.obj")
    check_release_lan.verify_object(objdump, http, check_release_lan.BATCH)
    check_release_lan.verify_object(objdump, checksum, check_release_lan.HINT)
    inspect_pe.inspect(pe, objdump, "hint", True)
    print("PASS: matched", len(checked), "linked kernels,", sum(v["checked"] for v in checked.values()),
          "non-relocation bytes, scheduling symbol and active TCP checksum route")
    return dict(xbe=digest(xbe), pe=digest(pe), objects={o.name:digest(o) for o in objects},
                comparisons=checked, tx_handoff=handoff, http=digest(http), checksum=digest(checksum))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="fresh xbox/build/omega-xodk built with Ninja")
    parser.add_argument("--objdump", default="llvm-objdump")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = audit(args.out.resolve(), args.objdump)
    print("XBE SHA-256", report["xbe"])
    if args.report:
        with args.report.open("x", newline="\n") as output:
            output.write(json.dumps(report, indent=2) + "\n")
