# SPDX-License-Identifier: LGPL-2.1-or-later
from configure import sp,compile,base,llvm,root
from pathlib import Path
import shutil,sys
prior=base
source=prior/'prefetch'
def patch(text):
    key='#include "threadframe.h"'
    assert text.count(key)==1
    text=text.replace(key,key+'\n#include "reuse.h"')
    a=text.index('    qpix_op[luma_xy](dest_y, src_y, sl->mb_linesize);')
    b=text.index('    if (CONFIG_GRAY',a)
    original=text[a:b]
    return text[:a]+'''    const int wide=qpix_op==h->h264qpel.put_h264_qpel_pixels_tab[0] ||
                   qpix_op==h->h264qpel.avg_h264_qpel_pixels_tab[0];
    const int mid=qpix_op==h->h264qpel.put_h264_qpel_pixels_tab[1] ||
                  qpix_op==h->h264qpel.avg_h264_qpel_pixels_tab[1];
    const int side=wide?16:mid?8:0;
    if (p3_eligible(emu,pixel_shift,chroma_idc,sl->is_complex,
                    h->avctx->active_thread_type,side,luma_xy)) {
        // The non-square partitions use two successive square qpel calls of
        // side length resolved from the qpel table. Source and scratch destinations use equal pitch.
        const int idx=wide?0:1;
        int avg=qpix_op==h->h264qpel.avg_h264_qpel_pixels_tab[idx];
        p3_cached(qpix_op[luma_xy],dest_y,src_y,sl->mb_linesize,side,luma_xy,avg);
        if(!square)p3_cached(qpix_op[luma_xy],dest_y+delta,src_y+delta,
                            sl->mb_linesize,side,luma_xy,avg);
    }else{
'''+original+'    }\n\n'+text[b:]
def generate():
    shutil.copyfile(source/'h264_mb_template.c','h264_mb_template.c')
    Path('reuse.c').write_text(patch((source/'h264_mb.c').read_text()),newline='\n')
    s=Path('reuse.c').read_text()
    Path('part.h').write_text(s[s.index('static av_always_inline void mc_dir_part('):s.index('static av_always_inline void mc_part_std(')],newline='\n')
    for name,flags in [('reuse',[]),('reuse-count',['-DP3_STATS'])]:
        compile('reuse.c',name+'.o',['-Wno-shift-op-parentheses',*flags])
def test():
    compile('verify.c','verify.obj',['-fno-builtin','-fno-strict-aliasing','-DP3_STATS'])
    files=['verify.obj',base/'fusion.o']+[prior/i for i in 'refq2.obj refc.obj fpel.o h264_qpel_8bit.o h264_chromamc.o'.split()]
    sp.run([llvm/'lld-link.exe','/machine:x86','/entry:check','/subsystem:console','/nodefaultlib','/safeseh:no','/out:check.exe',*files],check=True)
    proc=sp.run([base/'check.exe'],creationflags=sp.BELOW_NORMAL_PRIORITY_CLASS)
    if proc.returncode!=19:raise RuntimeError(proc.returncode)
    print('PASS exact result cache, forced collisions, negative pitches, epochs, average, no emulated edges.')
if __name__=='__main__':
    generate()
    if 'buildonly' not in sys.argv:test()
