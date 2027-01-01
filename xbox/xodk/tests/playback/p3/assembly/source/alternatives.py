# SPDX-License-Identifier: LGPL-2.1-or-later
"""Scratch only. Run beside generated fusion.c and fusion.cmake. No SDK writes."""
from pathlib import Path
import sys
import axis,integer,window,mulhi
from configure import root,base,compile
if any((p/'.git').exists() for p in [base,base.parent]) or (base/'fusion.c').is_file() is False:
    raise SystemExit("Use a separate scratch directory containing the generated fusion trial")

def write(path,text):
    if path.is_file() and path.read_text()!=text:
        raise SystemExit('Conflicting output, choose a new scratch folder: '+str(path))
    path.write_text(text,newline='\n')

def recipe(tag,old,obj):
    path=(base/'fusion.cmake').read_text()
    needle='/' + old + '"'
    assert path.count(needle)==1
    write(base/(tag+'.cmake'),path.replace(needle,'/'+obj+'"'))

def specialize(p):
    assert p in [1344,1408]
    body=[]
    for plane,rows,stride in [('y',8,p),('u',2,p//2),('v',2,p//2)]:
        body += [f'          "prefetcht0 {32+i*stride}(%[{plane}])\\n\\t"' for i in range(rows)]
    return '''    if (sy == %d && sc == %d) {
        const int oy = (mb_x & 1) * %d;
        const int oc = (mb_x & 3) * %d;
        __asm__ volatile (
%s
          ::[y]"r"(y+oy), [u]"r"(u+oc), [v]"r"(v+oc));
        return;
    }
'''%(p,p//2,8*p,p,'\n'.join(body))

def motion(tag):
    text=(base/'fusion.c').read_text()
    if tag=='axis':text=axis.apply_axis(text)
    elif tag=='integer':text=integer.apply_integer(text)
    elif tag=='window':text=window.patched(text)
    elif tag=='mulhi':text=mulhi.generate(base/'fusion.c')
    elif tag=='selected':
        v=axis.apply_axis(text,'v')
        for op in ['put','avg']:
            for width in [8,16]:
                key=f'static void u{op}_h264_qpel{width}_mc02_mmxext('
                a=v.index(key)
                i=text.index(key)
                text=text[:i]+v[a:v.index('}',a)+1]+text[text.index('}',i)+1:]
        text=integer.apply_integer(window.patched(text))
    else:raise ValueError(tag)
    write(base/(tag+'.c'),text)
    compile(tag+'.c',tag+'.o',['-Wno-pointer-sign'])
    recipe(tag,'fusion.o',tag+'.o')

def macro(tag):
    src=base/'prefetch'
    folder=base/tag
    folder.mkdir(exist_ok=True)
    text=(src/'h264_mb.c').read_text()
    write(folder/'h264_mb_template.c',(src/'h264_mb_template.c').read_text())
    if tag in ['triplet','joint1408']:
        srcmc=(root/'libavcodec/h264_mc_template.c').read_text()
        key='        mc_part(h, sl, 0, 1, 16, 0, dest_y, dest_cb, dest_cr, 0, 0,'
        assert srcmc.count(key)==1
        write(folder/'h264_mc_template.c',srcmc.replace(key,(base/'triplet.inc').read_text()+key))
        text='#include "../triplet.h"\n'+text
    if tag!='triplet':
        i=text.index('    y += 32 + ((mb_x & 1)')
        text=text[:i]+specialize(int(tag[-4:]))+text[i:]
    write(folder/'experiment.c',text)
    compile(folder/'experiment.c',tag+'.o',['-Wno-shift-op-parentheses'])
    recipe(tag,'cache.o',tag+'.o')

def cabac():
    src=base/'entropy-out'
    head=(src/'mvfast.h').read_text()
    a=head.index('    AV_COPY128(mv_dst + 0')
    b=head.index('    if (CABAC(h))',a)
    head=head[:a]+'    p3_write_rows(mv_dst,mv_src,b_stride);\n'+head[b:]
    a=head.index('        ref_index[0 + 0 * 2] =')
    b=head.index('\n    }',a)
    head=head[:a]+'        p3_refs(ref_index,ref_cache+scan8[0]);'+head[b:]
    write(base/'mv-asm.h',head)
    text=(src/'fastcache.c').read_text()
    assert text.count('#include "mvfast.h"')==1
    write(base/'packed.c',text.replace('#include "mvfast.h"','#include "packed.h"\n#include "mv-asm.h"'))
    compile('packed.c','packed.o',['-mno-stackrealign','-I',src])
    recipe('packed','entropy-out/fastcache.o','packed.o')

if __name__=='__main__':
    for tag in sys.argv[1:]:
        if tag=='packed':cabac()
        elif tag in ['stride1344','stride1408','triplet','joint1408']:macro(tag)
        else:motion(tag)
        print('Built',tag)
