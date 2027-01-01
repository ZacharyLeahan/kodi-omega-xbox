# SPDX-License-Identifier: LGPL-2.1-or-later
from front import make
from dense import checked,HERE,target
import argparse,sys
from pathlib import Path

def escaped(text):
    s=make(text)
    s=checked(s,"(DENSE_LONG ? 1296 : 1024)","(DENSE_LONG ? 1552 : 1024)")
    s=checked(s,"            v->level = sign ? -e->level : e->level;",
              """            v->level = sign ? -e->level : e->level;
            const unsigned delta = ff_h263_rl_inter.max_level[e->run>>7][(e->run-1)&63] * (q ? 2*q : 1);
            xbox_vlc[q][1296+e->run].level = delta;""")
    # E1 is the seven-bit escape code + leading zero, then a complete
    # second signed code. Keep all nested escapes with FFmpeg.
    s=checked(s,'''            if (!v.bits) goto done;
            i += v.run;''','''            if (!v.bits && (reservoir >> 24)==6 && pos<=limit) {
                const uint8_t *a = buffer+(pos>>3);
                reservoir = (((uint32_t)a[0]<<24)|((uint32_t)a[1]<<16)|
                             ((uint32_t)a[2]<<8)|a[3]) << (pos&7);
                unsigned second=reservoir<<8;
                v=table[second>>22];
                if (!v.bits && (second>>19)<272)
                    v=table[1024+(second>>19)];
                if (v.bits) {
                    int adj=table[1296+v.run].level;
                    v.level+=v.level<0 ? -adj : adj;
                    v.bits+=8;
                }
            }
            if (!v.bits) goto done;
            i += v.run;''')
    i=s.index('        "jmp 8f\\n"\n        "5:\\n"')
    j=s.index('        "5:\\n"',i)
    s=s[:i]+r'''        "sub eax,192\n"
        "cmp eax,31\n"
        "ja 8f\n"
        "cmp edi,[esp+4]\n"
        "ja 8f\n"
        "mov eax,edi\n"
        "mov esi,[esp+8]\n"
        "mov ecx,edi\n"
        "shr eax,3\n"
        "and ecx,7\n"
        "mov esi,[esi+eax]\n"
        "bswap esi\n"
        "shl esi,cl\n"
        "mov eax,esi\n"
        "shr eax,14\n"
        "and eax,1023\n"
        "mov ecx,[ebp+eax*4]\n"
        "test cl,cl\n"
        "jnz 10f\n"
        "mov eax,esi\n"
        "shr eax,11\n"
        "and eax,8191\n"
        "cmp eax,272\n"
        "jae 8f\n"
        "mov ecx,[ebp+eax*4+4096]\n"
        "test cl,cl\n"
        "jz 8f\n"
        "10:\n"
        "movzx eax,ch\n"
        "mov eax,[ebp+eax*4+5184]\n"
        "test ecx,ecx\n"
        "jns 11f\n"
        "neg eax\n"
        "11:\n"
        "add ecx,eax\n"
        "add ecx,8\n"
        "jmp 3b\n"
'''+s[j:]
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
    src=out/"denseescape.c"
    src.write_text(escaped((ff/"libavcodec/mpeg4videodec.c").read_text()),newline="\n")
    target(ff,out,src)
