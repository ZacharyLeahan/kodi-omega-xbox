# SPDX-License-Identifier: GPL-2.0-or-later
"""Audit the exact three substitutions in the paired private LLD response files.

This never executes a link. Use only trusted local response files. Check the
installed XBE and instructions separately. Hashes pin this run, not all rebuilds.
"""
from pathlib import Path
import argparse,hashlib,re

PIN={
 'vlc.o':'4d17526fa95980625f68d9b4bfc847ab27216ea7417f8d6410675980230a2125',
 'both.o':'cb93c02bb47085a377ec2b486b11bac202a01f678c987be292491af1357f265b',
 'original':'1ac7a7a48547a7590e992b58cda91eb1a6a6812f79d55a3eed4b23f1deabdfc8',
 'denseescape.o':'61d8dfa5ec840aa2f3ec77fafad1207d192860d76059056317ed209e22f6b148',
 'hint.o':'6bde3788a29d868f3d3515f97b2b6a78daffe16568dd86108bf18f20831d2cde',
 'batch2.obj':'0fb584e166d39a69611a8fc7663687d977c441aff72ad0ddf24e86418ba78417',
}

def verify(a,b):
    if len(a)!=712 or len(b)!=713:
        raise ValueError('Unexpected response length')
    expected=list(a)
    rows=[(a[3],'vlc.o'),(a[4],'both.o'),(a[659],'original'),
          (b[3],'denseescape.o'),(b[5],'hint.o'),(b[660],'batch2.obj')]
    expected[3]=b[3]
    expected[659]=b[660]
    expected.insert(5,b[5])
    if b!=expected:
        raise ValueError('An unrelated response argument changed')
    for arg,key in rows:
        path=Path(arg)
        pattern=r'XboxHttpFile[.]cpp[a-f0-9]*[.]obj' if key=='original' else re.escape(key)
        if not path.is_absolute() or not re.fullmatch(pattern,path.name):
            raise ValueError('Unexpected link input '+key)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=PIN[key]:
            raise ValueError('Object mismatch '+key)
    return len(b)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('control',type=Path)
    p.add_argument('candidate',type=Path)
    args=p.parse_args()
    total=verify(args.control.read_text().splitlines(),args.candidate.read_text().splitlines())
    print(total,'response lines, two substitutions, one insertion, six pinned objects')
