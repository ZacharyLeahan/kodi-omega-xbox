# SPDX-License-Identifier: LGPL-2.1-or-later
"""Rebuild the isolated PowerShell experiment. Inputs are local source trees."""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

work = Path(__file__).resolve().parent
old = Path(os.environ["FFMPEG_44"]).resolve()
ref = Path(os.environ["FFMPEG_REF"]).resolve()
omega = Path(os.environ["FFMPEG_PATCHED"]).resolve()
legacy = work / "src"
legacy.mkdir(exist_ok=True)
for line in (work / "source-hashes.txt").read_text().splitlines():
    sha, relative = line.split()
    path = old / relative
    data = path.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError(f"expected FFmpeg n4.4 {relative}")
    (legacy / path.name).write_bytes(data)
for source in ("h264dsp_template.c", "xbox_h264_mmx.h"):
    shutil.copyfile(omega / "libavcodec" / source, work / source)
shutil.copyfile(ref / "libavcodec/h264dsp.c", work / "h264dsp.c")
if "xbox_" in (ref / "libavcodec/h264qpel_template.c").read_text():
    raise ValueError("FFMPEG_REF must point at the unmodified n9.1 kernels")
if "xbox_biweight" not in (work / "h264dsp_template.c").read_text():
    raise ValueError("FFMPEG_PATCHED must contain the Omega Pentium III patch")
for entry in ["configure", "trial", "dsp", "validate", "validate_dsp"]:
    subprocess.run([sys.executable, work / (entry + ".py")], check=True, cwd=work)
import configure
configure.args.remove("-DHAVE_AV_CONFIG_H")
configure.args.remove("-DBUILDING_avcodec")
configure.compile("h264dsp.c", "h264dsp.o")
print("Verified. Select one CMAKE_PROJECT_INCLUDE from", work)
