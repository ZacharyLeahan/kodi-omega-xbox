# SPDX-License-Identifier: LGPL-2.1-or-later
"""Enable FFmpeg n9.1's x86 inline CABAC implementation for one object."""
from pathlib import Path

from configure import compile, root

source = root / "libavcodec/h264_cabac.c"
local = Path("h264_cabac.c")
if local.resolve() == source.resolve():
    raise ValueError("Use the isolated trial directory for generated sources")
prefix = '#include "config.h"\n#undef HAVE_INLINE_ASM\n#define HAVE_INLINE_ASM 1\n'
local.write_text(prefix + source.read_text(encoding="utf-8"), encoding="utf-8")
compile(local.name, "h264_cabac.o")
