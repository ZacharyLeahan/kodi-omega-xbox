# SPDX-License-Identifier: GPL-2.0-or-later
"""Verify every field against i686 FFmpeg headers without running target code."""
from pathlib import Path
import os
import subprocess
import sys
import re
import json
from slots import CONTEXTS, slots


def generate(out):
    headers = ["avcodec", *CONTEXTS]
    c = ['#include "config.h"', '#include <stddef.h>']
    c += [f'#include "libavcodec/{h}.h"' for h in headers]
    for slot in slots():
        ctx = CONTEXTS[slot['group']][0]
        c.append(f'_Static_assert(offsetof({ctx}, {slot["member"]}) == {slot["offset"]}, "ABI");')
    for field in ("codec_id", "bits_per_raw_sample", "lowres", "idct_algo"):
        c.append(f'const unsigned probe_{field} = offsetof(AVCodecContext, {field});')
    for name in ("AV_CODEC_ID_H264", "AV_CODEC_ID_MPEG4", "AV_CODEC_ID_MPEG2VIDEO", "FF_IDCT_XVID"):
        c.append(f"const unsigned probe_{name} = {name};")
    root, sdk, llvm = [Path(os.environ[k]) for k in ("FFMPEG_REF", "XODK_SDK", "LLVM_BIN")]
    args = ("--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls "
            "-U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc -DXODK=1 -D_XBOX=1 "
            "-D_ISOC11_SOURCE -D_FILE_OFFSET_BITS=64 -D_LARGEFILE_SOURCE -D_XOPEN_SOURCE=600 "
            "-std=c17 -U__STRICT_ANSI__ -DHAVE_AV_CONFIG_H -DBUILDING_avcodec").split()
    for d in ('include', 'include/stdlib', 'include/stdlib/c'):
        args += ['-isystem', sdk / d]
    args += ['-I', root, '-I', root / 'libavcodec', '-I', root / 'compat/stdbit']
    text = subprocess.check_output([llvm / "clang.exe", *args, "-x", "c", "-S", "-emit-llvm", "-o", "-", "-"],
                                   input="\n".join(c), text=True)
    result = {k: int(v) for k, v in re.findall(r"@probe_(\w+) = .*?constant i32 (\d+)", text)}
    if len(result) != 8:
        raise ValueError("Unexpected clang constants")
    result["slots"] = len(list(slots()))
    out.write_text(json.dumps(result, indent=2) + "\n", newline="\n")
    print(result)


if __name__ == "__main__":
    generate(Path(sys.argv[1]))
