# SPDX-License-Identifier: LGPL-2.1-or-later
"""Move reference-only prefetch targets beyond the rightmost interpolation tap."""
from pathlib import Path
from configure import base,compile,sp,llvm
import shutil,difflib
def generate(src,out):
    src=Path(src)
    folder=base/out
    folder.mkdir(exist_ok=True)
    before=(src/'h264_mb.c').read_text()
    key='''            const int c = (mx >> 1) + (my >> 1) * sl->uvlinesize;
            xbox_prefetch_mb(src[0] + mx + my * sl->mb_linesize,
                             src[1] + c, src[2] + c, sl->mb_x,'''
    assert before.count(key)==1
    # mx includes an 8-luma-pixel center displacement. xbox_prefetch_mb
    # then adds 32 bytes to every plane. Last luma six-tap sample = x+18,
    # last chroma bilinear sample = x+8. Address next line after the halo.
    replace='''            // Reference predictions only. Offset +18 instead of +8 before
            // the 32-byte line advance, beyond even the final six-tap pixel.
            const int ahead = mx + 10;
            const int c = (ahead >> 1) + (my >> 1) * sl->uvlinesize;
            xbox_prefetch_mb(src[0] + ahead + my * sl->mb_linesize,
                             src[1] + c, src[2] + c, sl->mb_x,'''
    after=before.replace(key,replace)
    (folder/'h264_mb.c').write_text(after,newline='\n')
    shutil.copyfile(src/'h264_mb_template.c',folder/'h264_mb_template.c')
    (folder/'ahead.patch').write_text(''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),'base/h264_mb.c','trial/h264_mb.c')),newline='\n')
    compile(folder/'h264_mb.c',out+'.o',['-Wno-shift-op-parentheses'])
    def names(p):
        return sp.check_output([llvm/'llvm-nm.exe','-g','--defined-only','--format=just-symbols',p],text=True).splitlines()
    if names(src.parent/'cache.o')!=names(base/(out+'.o')):raise RuntimeError('different symbols')
    for phase in range(32):
        for x in range(-128,129):
            src_x=phase+(x>>2)
            target=src_x+8+10+32
            chroma=((src_x+8+10)>>1)+32
            if (target>>5)<=((src_x+18)>>5):raise RuntimeError('overlap Y')
            if (chroma>>5)<=(((src_x>>1)+8)>>5):raise RuntimeError('overlap C')
    print('PASS 8224 luma and chroma line checks')
if __name__=='__main__':
    generate('prefetch','ahead')
