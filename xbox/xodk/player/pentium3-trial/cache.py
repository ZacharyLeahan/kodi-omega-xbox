# SPDX-License-Identifier: LGPL-2.1-or-later
# Generate the 32-byte-line scheduling trial without modifying either source tree.
from configure import *
import difflib

src = root / 'libavcodec'
folder = Path('prefetch')
folder.mkdir(exist_ok=True)
mb = (src / 'h264_mb.c').read_text()
title = 'static av_always_inline void prefetch_motion'
mb=mb.replace(title,'''// Schedule 32-byte luma cache lines on a 16x16 macroblock grid.
// Two adjacent macroblocks issue eight hints apiece for the next two.
// Four adjacent macroblocks issue two hints per chroma plane apiece.
static av_always_inline void xbox_prefetch_mb(const uint8_t *y, const uint8_t *u,
                                              const uint8_t *v, int mb_x, int sy, int sc)
{
    y += 32 + ((mb_x & 1) * 8) * sy;
    const int c = 32 + (mb_x & 3) * 2 * sc;
    for (int i = 0; i < 8; i++)
        __builtin_prefetch(y + i * sy, 0, 3);
    __builtin_prefetch(u + c, 0, 3);
    __builtin_prefetch(u + c + sc, 0, 3);
    __builtin_prefetch(v + c, 0, 3);
    __builtin_prefetch(v + c + sc, 0, 3);
}

'''+title)
key='        int off       =  mx * (1<< pixel_shift) +'
assert mb.count(key)==1
mb=mb.replace(key,'''        if (!pixel_shift && chroma_idc == 1) {
            const int c = (mx >> 1) + (my >> 1) * sl->uvlinesize;
            xbox_prefetch_mb(src[0] + mx + my * sl->mb_linesize,
                             src[1] + c, src[2] + c, sl->mb_x,
                             sl->linesize, sl->uvlinesize);
            return;
        }
'''+key)
t=(src/'h264_mb_template.c').read_text()
i=t.index('    h->vdsp.prefetch(dest_y ')
j=t.index('\n',t.index('    h->vdsp.prefetch(dest_cb ',i))
t=t[:i]+'''    if (!PIXEL_SHIFT && !chroma422) {
        xbox_prefetch_mb(dest_y, dest_cb, dest_cr, mb_x, sl->linesize, sl->uvlinesize);
    } else {
''' + '\n'.join('    '+l for l in t[i:j].splitlines()) + '\n    }'+t[j:]
patch=[]
for n,s in [('h264_mb.c',mb),('h264_mb_template.c',t)]:
    (folder/n).write_text(s)
    patch.extend(difflib.unified_diff((src/n).read_text().splitlines(True),s.splitlines(True),'a/libavcodec/'+n,'b/libavcodec/'+n))
(folder/'cache.patch').write_text(''.join(patch), newline='\n')
compile(folder/'h264_mb.c','cache.o')
