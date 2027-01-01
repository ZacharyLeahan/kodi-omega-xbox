# SPDX-License-Identifier: LGPL-2.1-or-later
"""Isolate a no-prefix inter-block control with n9.1's original parser."""
from dense import target,FILE,checked
from pathlib import Path
import argparse,hashlib


def generate(text):
    if hashlib.sha256(text.encode()).hexdigest()!=FILE:
        raise ValueError("Expected FFmpeg n9.1")
    # Make the ordinary call-site flags compile-time constants. Keep
    # the original parser body, buffer checks, escapes and error paths.
    text=checked(text,"static inline int mpeg4_decode_block(",
                 "static av_always_inline int mpeg4_decode_block(")
    return text+"""
/* Local test entry. Not linked into an Xbox application. */
__attribute__((used,noinline,cdecl)) static int
stock_inter(Mpeg4DecContext *ctx, int16_t *block, int n, const uint32_t *ignored)
{
    return mpeg4_decode_block(ctx,block,n,1,0,0,0);
}
"""


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ff",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    ff,out=a.ff.resolve(),a.out.resolve()
    out.mkdir(exist_ok=False)
    src=out/"stock.c"
    src.write_text(generate((ff/"libavcodec/mpeg4videodec.c").read_text()),newline="\n")
    target(ff,out,src)
