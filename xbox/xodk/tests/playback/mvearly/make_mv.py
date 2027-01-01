# SPDX-License-Identifier: LGPL-2.1-or-later
"""Build offline XODK FFmpeg n9.1 control and early MPEG-4 motion candidates."""
from pathlib import Path
import hashlib,argparse,os,sys,subprocess as sp,shlex,json
here=Path(__file__).resolve().parent
fast='luma frame wave fresh smart allmb'.split()
modes='off y full thin split'.split()+fast
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def replace(text,old,new):
    if text.count(old)!=1:raise ValueError('Expected exactly once '+old[:65])
    return text.replace(old,new)
def derive(source,mode):
    if mode=='off':
        return replace(source,'    prefetch_motion(s, ref_picture, dir);','''    /* Keep other codecs' strategy. MPEG-4 uses no late speculative offset. */
    if (s->codec_id != AV_CODEC_ID_MPEG4)
        prefetch_motion(s, ref_picture, dir);''')
    if mode not in modes:raise ValueError(mode)
    code='#define XBOX_MV_CHROMA '+str(int(mode not in ('y','luma')))+'\n#define XBOX_MV_THIN '+str(int(mode=='thin'))+'\n'+(here/'prefetch.inc').read_text()+'\n'
    if mode in fast:
        a=code.index('static av_always_inline int xbox_mv_plan(')
        b=code.index('#ifndef XBOX_MV_HINT',a)
        code=code[:a]+(here/'frame.inc').read_text()+'\n'+code[b:]
        source=replace(source,'        h->decode_mb = mpeg4_decode_mb;','        h->decode_mb = xbox_mv_first;')
        source=replace(source,'    h->decode_mb   = mpeg4_decode_mb;','    h->decode_mb   = xbox_mv_plain;')
        source=replace(source,'FF_CODEC_DECODE_CB(ff_h263_decode_frame),','FF_CODEC_DECODE_CB(xbox_mv_frame),')
    marker='static int mpeg4_decode_mb(H263DecContext *const h)'
    source=replace(source,marker,code+marker)
    loop='''        for (i = 0; i < 6; ++i) {
            if (!(cbp & 32))
                h->c.block_last_index[i] = -1;
            else if (xbox_inter_block(ctx, h->block[i], i, prefix) < 0)
                return AVERROR_INVALIDDATA;
            cbp += cbp;
        }'''
    guard='''        XboxMvPlan mv;
        if (xbox_mv_plan(&mv, &h->c, cbp)) {
'''
    if mode in fast:
        guard=guard.replace('if (xbox_mv_plan(', 'if (h->decode_mb == mpeg4_decode_mb && xbox_mv_plan(')
    if mode in ('split','wave'):
        # Straight line six-way loop on success only. Advance cbp exactly as before.
        for j in range(6):
            if j<4:
                guard+=f'            xbox_mv_four(mv.y + {4*j} * mv.ys, mv.ys);\n'
            else:
                guard+='            xbox_mv_eight(mv.'+('u' if j==4 else 'v')+', mv.cs);\n'
            guard+=f'''            if (!(cbp & 32))
                h->c.block_last_index[{j}] = -1;
            else if (xbox_inter_block(ctx, h->block[{j}], {j}, prefix) < 0)
                return AVERROR_INVALIDDATA;
            cbp += cbp;
'''
        guard+='            i = 6;\n        } else {\n'+'\n'.join('    '+l for l in loop.splitlines())+'\n        }'
    elif mode in ('fresh','smart','allmb'):
        guard+='''            if (((uintptr_t)mv.y & 31) < 16) {
                xbox_mv_eight(mv.y, mv.ys);
                xbox_mv_eight(mv.y + 8 * mv.ys, mv.ys);
            }
            if (((uintptr_t)mv.u & 31) < 8) {
                xbox_mv_eight(mv.u, mv.cs);
                xbox_mv_eight(mv.v, mv.cs);
            }
        }
'''+loop
    else:
        guard+='''            xbox_mv_eight(mv.y, mv.ys);
            xbox_mv_eight(mv.y + 8 * mv.ys, mv.ys);
'''
        if mode not in ('y','luma'):
            guard+='''            xbox_mv_eight(mv.u, mv.cs);
            xbox_mv_eight(mv.v, mv.cs);
'''
        guard+='        }\n'+loop
    if mode in ('smart','allmb'):
        guard=guard.replace('            if (((uintptr_t)mv.y', '''            const int moving = ((unsigned)h->c.mv[0][0][0] + 15u > 30u ||
                                (unsigned)h->c.mv[0][0][1] + 15u > 30u);
            if (moving || ((uintptr_t)mv.y''').replace('            if (((uintptr_t)mv.u', '            if (moving || ((uintptr_t)mv.u')
    if mode=='allmb':
        guard=guard.replace('xbox_mv_plan(&mv, &h->c, cbp)', 'xbox_mv_plan(&mv, &h->c, 1)')
        # A real skip has a fully known zero motion vector but no residual loop.
        # Insert at the same conceptual point, after vector initialization.
        skip='                    h->c.mb_skipped  = 1;'
        start=source.index(marker+'\n{')
        old=source[start:]
        active=guard[:guard.index('            const int moving')]
        emit=guard[guard.index('            if (moving ||'):guard.index('        }\n'+loop)].replace('moving || ', '')
        block=active+emit+'        }'
        new=skip+'\n'+'\n'.join('            '+line for line in block.splitlines())
        source=source[:start]+replace(old,skip,new)
    return replace(source,loop,guard)
def source(ff,short,mode,out):
    if mode=='off':
        src=ff/'libavcodec/mpegvideo_motion.c'
        if hashlib.sha256(src.read_text().encode()).hexdigest()!='591aea3dabff7b1837f0cf81031ccf061e663c6665a4f2d9442ba03143b9dcb6':
            raise ValueError('Require the n9.1 MPEG motion source')
    else:
        src=short
        if sha(src)!='224f50ed9e603e5c28950c59b89def46f85dd24a6c71bd6a533953301b5cc2ad':
            raise ValueError('Expected signed 10-bit short.c')
    p=out/('mv-'+mode+'.c')
    p.write_text(derive(src.read_text(),mode),newline='\n')
    return p
def pin(ff):
    for name,digest in {
        'h263dec.c':'93b6944b03fd4209e66382df795e47cc4527a98afae408d3a6bed88d1350a37d',
        'mpegvideo_dec.c':'e69135fb5cf964bcbfc8f8bd11fc9d7f44664149e94e82244daeb9b724969f6e',
        'mpegvideo_motion.c':'591aea3dabff7b1837f0cf81031ccf061e663c6665a4f2d9442ba03143b9dcb6',
        'mpeg4videodec.c':'5159fd9af46601b724f30cf9fa8f8c9eba4b5ef62bebebc5ea94556945e2e12c',
    }.items():
        p=ff/'libavcodec'/name
        if hashlib.sha256(p.read_text().encode()).hexdigest()!=digest:
            raise ValueError('Revalidate frame scheduling and reference lifetime for '+name)
def target(ff,short,out,mode):
    llvm=Path(os.environ['LLVM_BIN']).resolve(strict=True)
    sdk=Path(os.environ['XODK_SDK']).resolve(strict=True)
    c=source(ff,short,mode,out)
    obj=c.with_suffix('.o')
    flags='--target=i686-pc-windows-gnu -march=pentium3 -mstackrealign -femulated-tls -U__MINGW32__ -U__MINGW64__ -U_WIN32 -UWIN32 -nostdlibinc'.split()
    for d in ('include','include/stdlib','include/stdlib/c'):flags+=['-isystem',sdk/d]
    flags+=['-DXODK=1','-D_XBOX=1','-I'+ff.as_posix(),'-I'+ff.as_posix()+'/libavcodec']
    cfg=dict(l.split('=',1) for l in (ff/'ffbuild/config.mak').read_text().splitlines() if '=' in l)
    for k in ('CPPFLAGS','CFLAGS'):flags+=shlex.split(cfg[k].replace('$(SRC_PATH)',ff.as_posix()))
    sp.run([llvm/'clang.exe',*flags,'-DHAVE_AV_CONFIG_H','-c',c.name,'-o',obj.name],cwd=out,check=True)
    ref=ff/'libavcodec'/('mpegvideo_motion.o' if mode=='off' else 'mpeg4videodec.o')
    def symbols(p,flag):
        return sorted(sp.check_output([llvm/'llvm-nm.exe','-g',flag,'--format=just-symbols',p],text=True).split())
    for flag in ('--defined-only','--undefined-only'):
        if symbols(obj,flag)!=symbols(ref,flag):raise ValueError(f'Unexpected COFF symbols for {obj.name} {flag}')
    text=sp.check_output([llvm/'llvm-objdump.exe','-d','-Mintel','--no-show-raw-insn',obj],text=True)
    obj.with_suffix('.dis').write_text(text,newline='\n')
    n=text.count('prefetcht0')
    if n!={'off':0,'full':32,'split':32,'thin':16,'y':16,'luma':16,'frame':32,'wave':32,'fresh':32,'smart':32,'allmb':64}[mode]:raise ValueError(f'Unexpected hint count {mode} {n}')
    print(obj.name,n,'prefetcht0',sha(obj),flush=True)
    return {'source':sha(c),'object':sha(obj),'prefetcht0':n}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ffmpeg',type=Path)
    p.add_argument('short',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--mode',choices=modes+['all'],default='all')
    p.add_argument('--allow-new-compiler',action='store_true')
    a=p.parse_args()
    out=a.out.resolve();ff=a.ffmpeg.resolve(strict=True)
    if out.is_relative_to(ff) or out==here:raise ValueError('Separate output directory required')
    pin(ff)
    out.mkdir(parents=True,exist_ok=True)
    meta={m:target(ff,a.short.resolve(strict=True),out,m) for m in (modes if a.mode=='all' else [a.mode])}
    known=json.loads((here/'variants.json').read_text())
    for mode,rec in meta.items():
        if rec['source']!=known[mode]['source']:raise ValueError('Unexpected source digest for '+mode)
        if rec['object']!=known[mode]['object']:
            if not a.allow_new_compiler:raise ValueError('Unexpected COFF digest for '+mode)
            print('Non-reference object. Establish new build identity before timing.')
    (out/('manifest-'+a.mode+'.json')).write_text(json.dumps(meta,indent=2)+'\n')
