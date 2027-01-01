# SPDX-License-Identifier: LGPL-2.1-or-later
"""Exactly two signed primary symbols per guarded 32-bit reservoir."""
import argparse,sys
from pathlib import Path
from dense import HERE, checked, target
from escape import escaped


def couple(source):
    s=escaped(source)
    i=s.index('        "2:\\n"',s.index(" * 32-bit cdecl inter block reader"))
    j=s.index('        "3:\\n"',i)
    k=s.index('        "test esi,0x000fffff\\n"',j)
    end=s.index('        "jmp 1b\\n"',k)
    body=s[i:k]
    first=body.replace('        "3:\\n"\n','')
    # First direct code length <=10. The second sees >=32-7-10=15
    # real bits. Both long-code recovery paths finish the window.
    second=body.replace('        "2:\\n"\n','').replace('        "shl esi,cl\\n"\n','')
    s=s[:i]+first+second+s[end:]
    return s


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("ff",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--vlc",type=Path,default=HERE.parent/"vlc")
    a=p.parse_args()
    sys.path.insert(0,str(a.vlc.resolve()))
    ff,out=a.ff.resolve(),a.out.resolve()
    out.mkdir(exist_ok=False)
    src=out/"densepair.c"
    src.write_text(couple((ff/"libavcodec/mpeg4videodec.c").read_text()),newline="\n")
    target(ff,out,src)
