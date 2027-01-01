# SPDX-License-Identifier: LGPL-2.1-or-later
"""Optional independent CAVLC build and equivalence tests."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess

from build import FF, HERE, LLVM, SRC, cc, symbols, text_digest, verify
from specialize import fast_cache


def sparse(source):
    source = source.replace('static const VLCElem *coeff_token_vlc[17];', '''static const VLCElem *coeff_token_vlc[17];
// For nC < 4, one lookahead often describes the entire residual.
// High nibble = consumed bits. Low nibble 0 = no coefficient, else
// 1 + 2 * total_zeros + sign for a single trailing one. Zero = fallback.
static uint8_t xb_sparse[2][256];''')
    source = source.replace('    init_cavlc_level_tab();','''    // Derive a 512-byte shortcut directly from FFmpeg's initialized tables.
    // Accept only exact prefix matches that fit in this 8-bit lookahead.
    for (int t = 0; t < 2; ++t) {
        for (int i = 0; i < 256; ++i) {
            const VLCElem tok = coeff_token_vlc_original[t][i];
            if (tok.len <= 0)
                continue;
            if (tok.sym == 0) {
                xb_sparse[t][i] = tok.len << 4;
            } else if (tok.sym == 5 && tok.len <= 6) {
                const int sign = (i >> (7 - tok.len)) & 1;
                const int key = ((i << (tok.len + 1)) & 255) << 1;
                const VLCElem z = total_zeros_vlc[1][key];
                const int count = tok.len + 1 + z.len;
                if (z.len > 0 && count <= 8 && (unsigned)z.sym <= 6)
                    xb_sparse[t][i] = (count << 4) | (1 + 2 * z.sym + sign);
            }
        }
    }
    init_cavlc_level_tab();''')
    key='        coeff_token = get_vlc2(gb, coeff_token_vlc[total_coeff],'
    source=source.replace(key, '''        if (total_coeff < 4) {
            const unsigned tag = xb_sparse[total_coeff >> 1][show_bits(gb, 8)];
            if (tag) {
                const int packed = tag & 15;
                skip_bits(gb, tag >> 4);
                sl->non_zero_count_cache[scan8[n]] = !!packed;
                if (packed) {
                    const unsigned pos = scantable[(packed - 1) >> 1];
                    int value = (packed & 1) ? 1 : -1;
                    if (n < LUMA_DC_BLOCK_INDEX)
                        value = ((int)(value * qmul[pos] + 32)) >> 6;
                    if (h->pixel_shift)
                        ((int32_t *)block)[pos] = value;
                    else
                        block[pos] = value;
                }
                return 0;
            }
        }
''' + key)
    if source.count('xb_sparse[')!=4:raise ValueError('unexpected CAVLC input')
    return source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-cmake", type=Path, help="optional non-CAVLC kernels include")
    args = parser.parse_args()
    verify()
    for line in (HERE / "cavlc.sha256").read_text().splitlines():
        digest, name = line.split()
        data = (FF / name).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Expected FFmpeg n9.1 {name}")
    work = args.out.resolve()
    if work in (HERE, SRC, FF):
        raise ValueError("Choose a separate output directory")
    prelude = ""
    if args.base_cmake:
        cmake = args.base_cmake.resolve()
        if any(tag in cmake.read_text() for tag in ("h264_cavlc.o", "vlcsparse.o")):
            raise ValueError("Base CMake file already selects a CAVLC object")
        prelude = f'include("{cmake.as_posix()}")\n'
    work.mkdir(exist_ok=True, parents=True)
    os.chdir(work)
    for name in ("rows.h", "vlccheck.c", "vlcwrap.h", "vlcstubs.c", "cachecheck.h"):
        shutil.copyfile(HERE / name, name)
    original = (SRC / "h264_cavlc.c").read_text()
    candidate = sparse(fast_cache(SRC, original))
    Path("vlcsparse.c").write_text(candidate)
    # Suppress two existing warnings in h264_cavlc.c for both paths.
    flags = ["-Wno-pointer-sign", "-Wno-shift-op-parentheses"]
    cc(SRC / "h264_cavlc.c", "origvlc.o", *flags)
    cc("vlcsparse.c", "vlcsparse.o", *flags)
    if symbols("origvlc.o") != symbols("vlcsparse.o"):
        raise ValueError("Unexpected symbols for vlcsparse")
    # The remaining options belong only to the freestanding host executable.
    for api, source in (("ref", original), ("opt", candidate)):
        core = source.split("static av_always_inline\nint decode_luma_residual(")[0]
        path = Path(api + "vlc.c")
        header = f"#define API {api}\n#define ff_h264_decode_init_vlc {api}init\n"
        path.write_text(header + core + '\n#include "vlcwrap.h"\n')
        cc(path, api + "vlc.o", "-mno-stack-arg-probe", *flags)
    cc(SRC / "vlc.c", "vlc.o", "-mno-stack-arg-probe")
    cc(FF / "libavutil/reverse.c", "reverse.o", "-mno-stack-arg-probe")
    cc("vlccheck.c", "vlccheck.o", "-mno-stack-arg-probe", "-fno-builtin")
    cc("vlcstubs.c", "vlcstubs.o", "-mno-stack-arg-probe", "-fno-builtin")
    subprocess.run([
        LLVM / "lld-link.exe", "/out:vlccheck.exe", "/entry:entry", "/nodefaultlib",
        "/machine:x86", "/subsystem:console", "/safeseh:no", "/opt:ref",
        "refvlc.o", "optvlc.o", "vlccheck.o", "vlcstubs.o", "vlc.o", "reverse.o"
    ], check=True)
    code = subprocess.run([Path("vlccheck.exe").resolve()], timeout=120).returncode
    if code != 19:
        raise RuntimeError(f"32-bit CAVLC comparison failed with exit code {code}")
    size, digest = text_digest("vlcsparse.o")
    print("vlcsparse PASS", size, "text bytes", digest)
    config = '''if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  function(add_xbox_cavlc)
    target_sources(xbmc PRIVATE "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/vlcsparse.o")
  endfunction()
  cmake_language(DEFER CALL add_xbox_cavlc)
endif()
'''
    Path("vlcsparse.cmake").write_text(prelude + config, newline="\n")


if __name__ == "__main__":
    main()
