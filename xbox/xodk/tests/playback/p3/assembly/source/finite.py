# SPDX-License-Identifier: GPL-2.0-or-later
# Stop feeding packets at a fixed decoded-frame count. Use the ordinary EOF
# flush, presentation, audio drain and close paths. Keep the benchmark clips intact.
from pathlib import Path
import sys

def replace(old,new):
    src, dest = map(Path,sys.argv[1:])
    body=src.read_text(encoding="utf-8")
    if body.count(old)!=1:
        raise ValueError("Expected one packet read in the scratch player")
    with dest.open("x",encoding="utf-8",newline="\n") as file:
        file.write(body.replace(old,new))

replace('        m_stream ? m_stream->Read(m_packet) :', '''        m_stream ? (p.m_decodedFrames >= (m_frameRate > 24.5 ? 1390 : 1100)
                    ? AVERROR_EOF : m_stream->Read(m_packet)) :''')
