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


def audit(root, objdump):
    cache = (root / "CMakeCache.txt").read_text()
    for key, value in [("CMAKE_BUILD_TYPE", "Release"), ("KODI_XODK_OPTIMIZED_PLAYBACK", "ON"),
                       ("KODI_XEMU_RDRAND", "OFF")]:
        require(re.search(rf"(?m)^{key}:\w+={value}$", cache), f"Review {key}")
    for key in ("KODI_YOUTUBE_TRACE", "KODI_YOUTUBE_HARDWARE_TEST", "KODI_XBOX_STARTUP_DIAGNOSTICS"):
        require(not re.search(rf"(?m)^{key}:\w+=(ON|YES|TRUE|1)$", cache, re.I), key)
    pe = root / "omega.exe"
    xbe = root / "xiso/default.xbe"
    data = xbe.read_bytes().lower()
    for token in (b"yt-res.log", b"yt-stream.log", b"life.log", b"screen.bin",
                  b"boot.utc", b"xclip", b"h264.bin"):
        require(token not in data, f"Unexpected diagnostic marker {token!r}")
    subprocess.run([sys.executable, "-B", verify_http_abi.__file__, pe, "--xbe", xbe,
                    "--objdump", objdump, "--expect", "read-ahead"], check=True)
    manifest = (root / "omega-codecs/objects.cmake").read_text()
    objects = [Path(s) for s in re.findall(r"\[==\[(.+?\.o)\]==\]", manifest)]
    pins = json.loads((XODK / "player/codecs/pins.json").read_text())["code"]
    require(len(objects) == 14 and [o.name for o in objects] == list(pins), "Wrong kernel order")
    for obj in objects:
        require(kernels.code(obj)[1] == pins[obj.name], f"Wrong code in {obj.name}")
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
                comparisons=checked, http=digest(http), checksum=digest(checksum))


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
