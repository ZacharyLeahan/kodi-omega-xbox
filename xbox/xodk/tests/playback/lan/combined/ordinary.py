# SPDX-License-Identifier: GPL-2.0-or-later
"""Prepare an isolated combined LLD response for the ordinary Release experiment.

Use the expanded trusted CMake/Ninja object list from the paired Release recipe.
Leave the LLVM flags, project files and original output intact. No linking or
console access occurs. The supplemental object hashes identify this trial only.
"""
from pathlib import Path
import argparse,hashlib,re
from check_stack import PIN

def candidate(text,paths):
    files=text.split()
    if len(files)!=736 or any(not re.fullmatch(r'[-_a-zA-Z0-9./:+]+[.](o|obj|a)',s) for s in files):
        raise ValueError('Expected a plain object and archive list for ordinary Release')
    names=[s.split('/')[-1] for s in files]
    if names[:14]!=['fastcache.o','cache.o','fusion.o','mpeg4videodec.o','hpeldsp_init.o',
                    'fpel.o','h264_qpel_8bit.o','h264_chromamc.o','h264dsp.o','dsp.o',
                    'h264_idct.o','h264_deblock.o','bind.o','seek.o']:
        raise ValueError('Expected ordinary paired kernel inputs')
    http='XboxHttpFile.cpp.obj'
    if (names.count(http)!=1 or names.index(http)>=names.index('libavcodec.a')
        or names.index('libxodk.a')<14 or set(names).intersection(
            {'interrupts.o','stream-after.obj','audio-after.obj','hint.o','batch2.obj','denseescape.o'})):
        raise ValueError('Unexpected reader, observer, library order or substitution')
    result=[]
    expected=('denseescape.o','hint.o','batch2.obj')
    if len(paths)!=len(expected):
        raise ValueError('Three supplemental objects required')
    for key,path in zip(expected,paths):
        obj=path.resolve(strict=True)
        if obj.name!=key or not re.fullmatch(r'[-_a-zA-Z0-9./:+]+',obj.as_posix()):
            raise ValueError('Unexpected object name or unsupported path')
        if hashlib.sha256(obj.read_bytes()).hexdigest()!=PIN[key]:
            raise ValueError('Unverified trial object '+key)
        result.append(obj.as_posix())
    files[3],files[names.index(http)]=result[0],result[2]
    files.insert(5,result[1])
    return ' '.join(files)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('original',type=Path)
    p.add_argument('new',type=Path)
    p.add_argument('inputs',nargs=3,type=Path,metavar='OBJECT')
    args=p.parse_args()
    rendered=candidate(args.original.read_text(),args.inputs)
    with args.new.open('x',newline='') as out:
        out.write(rendered)
    print('Created a comparison response. Verify the final HTTP layout, imports and linked code.')
