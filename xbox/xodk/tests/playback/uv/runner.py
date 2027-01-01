#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Prepare the private U/V RAM runner from the staged early/runner.patch result."""
import argparse
import hashlib
from pathlib import Path
from build import checked

BASE = "5244ebfdf8e5f0433f619fcbeac9fb66298bee5ff7db851d2088b3b5beb3bfe5"
FINAL = "568236e9a4b0e6e05058bf1fc46ff9d1bdf9f0846240148d6a166bb001213561"


def prepare(source):
    if hashlib.sha256(source.encode()).hexdigest() != BASE:
        raise ValueError("Expected the unchanged staged 1,408-pitch early runner")
    text = checked(source, "if (p3_mask>5)", "if (p3_mask>3)")
    text = checked(text, "    if(signature>1)return false;",
                   """    if(signature>1 || !m_video || m_video->codec_id!=AV_CODEC_ID_H264 ||
        m_video->width!=1280 || m_video->height!=720)return false;""")
    text = checked(text, "        if(signature)hash=p3_mix(m_frame,hash);",
                   """        if(m_frame->format!=AV_PIX_FMT_YUV420P || m_frame->width!=1280 ||
           m_frame->height!=720 || m_frame->decode_error_flags)return false;
        if(signature)hash=p3_mix(m_frame,hash);""")
    if hashlib.sha256(text.encode()).hexdigest() != FINAL:
        raise ValueError("Runner source drift")
    return text


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path, help="fresh temporary .cpp file")
    a = p.parse_args()
    source = prepare(a.source.read_text())
    with a.out.open("x", newline="\n") as f:
        f.write(source)
    print("PASS 1,408-pitch UV runner", FINAL)
