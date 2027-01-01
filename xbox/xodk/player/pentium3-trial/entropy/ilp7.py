# SPDX-License-Identifier: LGPL-2.1-or-later
# Adapted to seven-register i386 from FFmpeg's upstream x86-64 decision
# scheduling (Ramiro Polla, c8020cf) and refill invariant (658b215).
import argparse
import os
import sys
from pathlib import Path

# Run either from its own folder next to recipe/ or put this file beside
# the portable build.py, which creates the verified fastcache reference.
here = Path(__file__).resolve().parent
if not (here / "build.py").exists():
    sys.path.insert(0, str(here.parent / "recipe"))
from build import SRC, build, verify


def ilp():
    src = SRC
    header=(src/'x86/cabac.h').read_text()
    begin=header.index('#define BRANCHLESS_GET_CABAC_UPDATE(ret, low, range, tmp)')
    end=header.index('#else /* HAVE_FAST_CMOV */',begin)
    header=header[:begin]+r'''// Compute floor(low / 2^17) + 1 while the LPS lookup is outstanding.
// For valid CABAC states, MPS iff this value is <= the MPS range.
// The XODK i386 target uses ECX to avoid an eighth integer register.
#define BRANCHLESS_GET_CABAC_UPDATE(ret, low, range, tmp)\
        "cmp    %%ecx       , "tmp"     \n\t"\
        "cmovae "tmp"       , "range"   \n\t"\
        "sbb    %%ecx       , %%ecx     \n\t"\
        "shl    $17         , "tmp"     \n\t"\
        "xor    %%ecx       , "ret"     \n\t"\
        "and    %%ecx       , "tmp"     \n\t"\
        "sub    "tmp"       , "low"     \n\t"
'''+header[end:]
    hot=header.index('#define BRANCHLESS_GET_CABAC(ret, retq,',begin)
    start=header.index('        "mov    "range"',hot)
    header=header[:start]+r'''        "lea    131072("low"), %%ecx                                    \n\t"\
        "shr    $17         , %%ecx                                     \n\t"\
'''+header[start:]
    modern=header.index('#define BRANCHLESS_GET_CABAC_REFILL',begin)
    bs=header[modern:header.index('#else /* __LZCNT__ */',modern)].replace('tzcnt','bsf  ')
    legacy=header.index('#define BRANCHLESS_GET_CABAC_REFILL',modern+1)
    end=header.index('#endif /* __LZCNT__ */',legacy)
    header=header[:legacy]+bs+header[end:]
    Path('xb_cabac.h').write_text(header)
    return Path('fastcache.c').read_text().replace('#include "cabac_functions.h"', '#include "xb_cabac.h"\n#include "cabac_functions.h"')


def main():
    parser = argparse.ArgumentParser(description="Optional i386 CABAC scheduling experiment")
    parser.add_argument("--out", type=Path, required=True, help="existing verified build.py output")
    args = parser.parse_args()
    verify()
    os.chdir(args.out.resolve())
    for f in ("previous.o", "ref.o", "check.o", "tables.o", "fastcache.c", "mvfast.h"):
        if not Path(f).is_file():
            raise ValueError("Run build.py successfully first using this output directory")
    base = Path("fastcache.cmake").read_text().split("if(CMAKE_SOURCE_DIR", 1)[0]
    build("ilp7", ilp(), base)


if __name__ == "__main__":
    main()
