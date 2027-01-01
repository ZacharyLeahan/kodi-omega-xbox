# SPDX-License-Identifier: LGPL-2.1-or-later
from dense import derive, checked, target, HERE
import argparse,sys
from pathlib import Path

def make(text):
    s=derive(text,True)
    # Eliminate the additional helper on i686. Retain the identical source
    # for the host specification.
    helper=(HERE/"reservoir.inc").read_text()
    s=checked(s,helper,"#if !defined(__i386__) || defined(DENSE_C_ONLY)\n"+helper+"\n#endif\n")
    i=s.index("            if (prefix && h->gb.size_in_bits >= 32)")
    j=s.index("            GET_RL_VLC(level, run, re, &h->gb, rl_vlc",i)
    s=s[:i]+"""            UPDATE_CACHE(re, &h->gb);
"""+s[j:]
    s=checked(s,"        store_coeff:\n","")
    i=s.index("static av_always_inline int mpeg4_decode_block_impl(")
    j=s.index("\n{",i)
    s=s[:j-1]+", unsigned initial_bit, int initial_i)"+s[j:]
    s=checked(s,"        OPEN_READER(re, &h->gb);\n        for (;;) {", """        OPEN_READER(re, &h->gb);
        if (prefix) { re_index=initial_bit; i=initial_i; }
        for (;;) {""")
    s=checked(s,"use_intra_dc_vlc,rvlc,NULL);","use_intra_dc_vlc,rvlc,NULL,0,-1);")
    i=s.index("static av_noinline int xbox_inter_block(")
    j=s.index("\n}",i)+2
    s=s[:i]+"""static __attribute__((noinline,used,cdecl)) int
dense_fallback(Mpeg4DecContext *ctx,int16_t *block,int n,const XboxVLC *prefix,
               unsigned initial_bit,int initial_i)
{
    return mpeg4_decode_block_impl(ctx,block,n,1,0,0,0,prefix,initial_bit,initial_i);
}

"""+(HERE/"front.inc").read_text()+s[j:]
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
    src=out/"densefront.c"
    src.write_text(make((ff/"libavcodec/mpeg4videodec.c").read_text()),newline="\n")
    target(ff,out,src)
