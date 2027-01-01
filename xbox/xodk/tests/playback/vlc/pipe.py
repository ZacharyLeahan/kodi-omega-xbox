# SPDX-License-Identifier: LGPL-2.1-or-later
"""Optional two-symbol pipe or secondary VLC extension over the i686 hot loop."""
from pathlib import Path
import sys,subprocess,os
import vlc,asm
here=Path(__file__).resolve().parent
def transform(s,mode):
    if mode=='wide':
        s=s.replace('        "shrl $22, %%eax', '        "movl %%eax, %%ecx\\n\\t"\n        "shrl $22, %%eax')
        s=s.replace('        "jz 2f\\n\\t"','''        "jz 3f\\n\\t"
        "4:\\n\\t"''')
        s=s.replace('        "2:"','''        "3:\\n\\t"
        "shrl $19, %%ecx\\n\\t"
        "cmpl $512, %%ecx\\n\\t"
        "jae 2f\\n\\t"
        "movl 4096(%%ebx,%%ecx,4), %%eax\\n\\t"
        "testl %%eax, %%eax\\n\\t"
        "jnz 4b\\n\\t"
        "2:"''')
        s=s.replace('const XboxVLC v = prefix[cache >> 22];','''XboxVLC v = prefix[cache >> 22];
        if (!v.bits && (cache >> 19) < 512)
            v = prefix[1024 + (cache >> 19)];''')
    if mode=='twin':
        i=s.index('        "movl (%%ebx,%%eax,4)')
        end=s.index('        "jmp 1b')
        tail=s[i:end]
        second='''        "shrl $22, %%esi\\n\\t"
        "movl %[table], %%ebx\\n\\t"
'''+tail.replace('(%%ebx,%%eax,4)','(%%ebx,%%esi,4)')
        s=s[:end]+second+s[end:]
        s=s.replace('        "movl (%%esi,%%eax)', '        "movl %[src], %%esi\\n\\t"\n        "movl (%%esi,%%eax)')
        s=s.replace('        "shrl $22, %%eax', '        "movl %%eax, %%esi\\n\\t"\n        "shrl $22, %%eax')
        s=s.replace('        "movzbl %%ah, %%ecx','        "shll %%cl, %%esi\\n\\t"\n        "movzbl %%ah, %%ecx',1)
        s=s.replace(': "S"(buffer),',': [src]"m"(buffer),').replace(': "ebx", "ecx",',': "ebx", "ecx", "esi",')
    return s

def newtext(text,mode):
    s=asm.asmderive(text,mode)
    orig=(here/'run.inc').read_text()
    patch=transform(orig,mode)
    if mode=='wide':
        s=s.replace('#define XBOX_LONG 0','#define XBOX_LONG 1').replace('&xbox_vlc[q][xbox_key(key)]','&xbox_vlc[q][consumed > 9 ? 1024+key : key>>3]')
        s=s.replace('static av_always_inline unsigned xbox_key(unsigned bits)','static av_unused av_always_inline unsigned xbox_key(unsigned bits)')
    assert s.count(orig)==1
    return s.replace(orig,patch)
def test(mode):
    src=(here/'loop-test.c').read_text().replace('#include "run.inc"',transform((here/'run.inc').read_text(),mode))
    if mode=='wide':
        src=src.replace('table[1024]','table[1536]').replace('i<1024;i++','i<1536;i++').replace('v->bits=3+random32()%8;', 'v->bits=3+random32()%(i<1024?8:11);')
        src=src.replace('                expected=', '''                if(!v.bits && key<64){
                    for(int b=10;b<13;b++) key=(key<<1)|((data[(refpos+b)>>3]>>(7-((refpos+b)&7)))&1);
                    v=table[1024+key];
                }
                expected=''')
    p=Path(os.environ['MOVIE_TEST_OUT']).resolve()/(mode+'-test.c')
    p.write_text(src)
    llvm=Path(os.environ['LLVM_BIN'])
    subprocess.run([llvm/'clang.exe','--target=i686-pc-windows-gnu','-march=pentium3','-mstackrealign','-fno-builtin','-nostdlibinc','-O3','-std=c17','-c',p,'-o',p.with_suffix('.obj')],check=True)
    subprocess.run([llvm/'lld-link.exe','/out:'+str(p.with_suffix('.exe')),'/entry:checkloop','/machine:x86','/nodefaultlib','/subsystem:console','/safeseh:no',p.with_suffix('.obj')],check=True)
    rc=subprocess.run([p.with_suffix('.exe')]).returncode
    if rc!=19:raise RuntimeError((mode,rc))
    print('PASS',mode,2621440)
