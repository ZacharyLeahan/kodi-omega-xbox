# SPDX-License-Identifier: LGPL-2.1-or-later
"""Private generated n9.1 MPEG-4 proof. No installed files or network operations."""
from pathlib import Path
import argparse
import hashlib
import os
import sys
import subprocess
import shlex

HERE = Path(__file__).resolve().parent
FILE = "5159fd9af46601b724f30cf9fa8f8c9eba4b5ef62bebebc5ea94556945e2e12c"


def checked(s, old, new):
    if s.count(old) != 1:
        raise ValueError(("Missing or duplicate anchor", old[:48]))
    return s.replace(old, new)


def derive(text, long):
    import vlc
    if hashlib.sha256(text.encode()).hexdigest() != FILE:
        raise ValueError("Expected n9.1 mpeg4videodec.c")
    s = vlc.derive(text, "long" if long else "short")
    s = checked(s, "#define XBOX_LONG ", f"#define DENSE_LONG {int(long)}\n#define XBOX_LONG ")
    s = checked(s, "(XBOX_LONG ? 1536 : 1024)", "(DENSE_LONG ? 1296 : 1024)")
    key = s.index("static av_always_inline unsigned xbox_key")
    tail = s.index("static av_cold void xbox_init_vlc", key)
    s = s[:key] + s[tail:]
    s = checked(s, """        if (!t)
            continue;
        for (unsigned key = 0; key < 8192; ++key) {""",
                """        for (unsigned k = 0; k < 1024; ++k)
            xbox_vlc[q][k].run = 64;
        if (!t)
            continue;
        for (unsigned key = 0; key < 8192; ++key) {""")
    s = checked(s, "            XboxVLC *v = &xbox_vlc[q][xbox_key(key)];",
                """            if (consumed > 9 && (!DENSE_LONG || key >= 272))
                continue;
            XboxVLC *v = &xbox_vlc[q][consumed > 9 ? 1024 + key : key >> 3];""")
    fn = "static av_always_inline int mpeg4_decode_block_impl("
    s = checked(s, fn, (HERE/"reservoir.inc").read_text()+"\n"+fn)
    i = s.index("            UPDATE_CACHE(re, &h->gb);\n            if (prefix)")
    j = s.index("            GET_RL_VLC(level, run, re, &h->gb, rl_vlc", i)
    return s[:i]+"""            if (prefix && h->gb.size_in_bits >= 32) {
                DenseState cursor = {re_index, i};
                const unsigned token = dense_run(h->gb.buffer, &cursor, block,
                                                scan_table+62, prefix, h->gb.size_in_bits-32);
                re_index = cursor.bit;
                i = cursor.index;
                if (token) {
                    level = (int16_t)(token >> 16);
                    goto store_coeff;
                }
            }
            UPDATE_CACHE(re, &h->gb);
"""+s[j:]


def target(ff, out, source):
    sdk = Path(os.environ["XODK_SDK"]).resolve(strict=True)
    llvm = Path(os.environ["LLVM_BIN"]).resolve(strict=True)
    cfg = dict(line.split("=",1) for line in (ff/"ffbuild/config.mak").read_text().splitlines() if "=" in line)
    args = ("--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls "
            "-U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc").split()
    for d in ("include","include/stdlib","include/stdlib/c"):
        args += ["-isystem",sdk/d]
    args += ["-DXODK=1", "-D_XBOX=1", "-I"+ff.as_posix(), "-I"+ff.as_posix()+"/libavcodec"]
    for name in ("CPPFLAGS","CFLAGS"):
        args += shlex.split(cfg[name].replace("$(SRC_PATH)",ff.as_posix()))
    obj = source.with_suffix(".o")
    subprocess.run([llvm/"clang.exe",*args,"-DHAVE_AV_CONFIG_H","-c",source.name,"-o",obj.name],
                   cwd=out, check=True)
    def globals_for(path,kind):
        return set(subprocess.check_output([llvm/"llvm-nm.exe","-g",kind,"--format=just-symbols",path],text=True).split())
    for kind in ("--defined-only","--undefined-only"):
        actual = globals_for(obj,kind)
        expected = globals_for(ff/"libavcodec/mpeg4videodec.o",kind)
        if expected != actual:
            raise ValueError(("ABI mismatch", kind, actual ^ expected))
    print(obj.name, hashlib.sha256(obj.read_bytes()).hexdigest(), flush=True)
    return obj


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ff", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--vlc", type=Path, default=HERE.parent/"vlc")
    a = p.parse_args()
    ff, out = a.ff.resolve(strict=True), a.out.resolve()
    if out.is_relative_to(ff):
        raise ValueError("Use a separate directory")
    out.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(a.vlc.resolve(strict=True)))
    source = (ff/"libavcodec/mpeg4videodec.c").read_text()
    for long in (False, True):
        f = out/("dense13.c" if long else "dense10.c")
        f.write_text(derive(source,long), newline="\n")
        target(ff, out, f)
