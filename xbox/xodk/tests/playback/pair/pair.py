# SPDX-License-Identifier: LGPL-2.1-or-later
"""Generate one alternative H.264 macroblock object from the existing cache trial."""
from pathlib import Path
import argparse,os,subprocess,hashlib,sys,shutil
here=Path(__file__).resolve().parent

def derive(src):
    a=src.index('        mc_dir_part(h, sl, &sl->ref_list[0][refn0], n, square, height, delta, 0,',src.index('static av_always_inline void mc_part_weighted'))
    b=src.index('        if (sl->pwt.use_weight == 2) {',a)
    text=src[:a]+(here/'raw.inc').read_text()+'\n'+src[b:]
    key='            int weight1 = 64 - weight0;'
    assert text.count(key)==1
    text=text.replace(key,'            if (swap) weight0 = 64 - weight0;\n'+key)
    key='static av_always_inline void mc_part_weighted'
    return text.replace(key,'#ifdef PAIR_STATS\nunsigned pair_count[3], pair_area[3];\n#endif\n'+key)

def prepare(src,out):
    out.mkdir(exist_ok=True,parents=True)
    text=(src/'h264_mb.c').read_text()
    assert 'xbox_prefetch_mb' in text
    (out/'h264_mb.c').write_text(derive(text),newline='\n')
    shutil.copyfile(src/'h264_mb_template.c',out/'h264_mb_template.c')

def target(prefetch,out):
    sys.path.insert(0,str(prefetch.parent))
    from configure import compile,llvm
    compile(out/'h264_mb.c',out/'pair.o',['-Wno-shift-op-parentheses'])
    symbols=subprocess.check_output([llvm/'llvm-nm.exe','-g',out/'pair.o'],text=True)
    assert '_ff_h264_hl_decode_mb' in symbols and 'pair_count' not in symbols
    print(symbols)
    print('SHA256',hashlib.sha256((out/'pair.o').read_bytes()).hexdigest())

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('prefetch',type=Path)
    parser.add_argument('out',type=Path)
    p=parser.parse_args()
    src,out=p.prefetch.resolve(strict=True),p.out.resolve()
    if out.is_relative_to(src):raise ValueError('Use a disposable output folder')
    prepare(src,out)
    target(src,out)
