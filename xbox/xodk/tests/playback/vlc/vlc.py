# SPDX-License-Identifier: LGPL-2.1-or-later
"""MPEG-4 inter coefficient reader experiment for FFmpeg n9.1."""
from pathlib import Path
import os,sys,subprocess,hashlib
here=Path(__file__).resolve().parent
def derive(text,mode='short'):
    assert mode in ('short','long')
    key='static inline int mpeg4_decode_block('
    start=text.index(key)
    body=text.index('\n{',start)
    signature=text[start:body]
    end=text.index('\n}',body)+2
    suffix=text[end:]
    fn=text[body:end]
    old='            GET_RL_VLC(level, run, re, &h->gb, rl_vlc, TEX_VLC_BITS, 2, 0);'
    assert fn.count(old)==1
    fn=fn.replace(old,'''            if (prefix) {
                const XboxVLC v = prefix[xbox_key(SHOW_UBITS(re, &h->gb, 13))];
                if (v.bits) {
                    SKIP_COUNTER(re, &h->gb, v.bits);
                    i += v.run;
                    level = v.level;
                    goto store_coeff;
                }
            }
'''+old)
    old='            ff_tlog(h->c.avctx, "dct['
    assert fn.count(old)==1
    fn=fn.replace(old,'        store_coeff:\n'+old)
    impl=signature.replace(key,'static av_always_inline int mpeg4_decode_block_impl(')[:-1]+', const XboxVLC *prefix)'
    wrap=signature+'''
{
    return mpeg4_decode_block_impl(ctx,block,n,coded,intra,use_intra_dc_vlc,rvlc,NULL);
}

static av_noinline int xbox_inter_block(Mpeg4DecContext *ctx, int16_t *block,
                                        int n, const XboxVLC *prefix)
{
    return mpeg4_decode_block_impl(ctx,block,n,1,0,0,0,prefix);
}'''
    text=text[:start]+'#define XBOX_LONG '+str(int(mode=='long'))+'\n'+(here/'prefix.inc').read_text()+'\n'+impl+fn+'\n\n'+wrap+suffix
    key='    INIT_FIRST_VLC_RL(ff_mpeg4_rl_intra, 554);'
    assert text.count(key)==1
    text=text.replace(key,key+'\n    xbox_init_vlc();')
    key='''    for (i = 0; i < 6; i++) {
        if (mpeg4_decode_block(ctx, h->block[i], i, cbp & 32, 0, 0, 0) < 0)
            return AVERROR_INVALIDDATA;
        cbp += cbp;
    }'''
    assert text.count(key)==1
    return text.replace(key,'''    {
        const unsigned q = ctx->mpeg_quant ? 0 : h->c.qscale;
        const XboxVLC *const prefix = q < 32 ? xbox_vlc[q] : NULL;
        for (i = 0; i < 6; ++i) {
            if (!(cbp & 32))
                h->c.block_last_index[i] = -1;
            else if (xbox_inter_block(ctx, h->block[i], i, prefix) < 0)
                return AVERROR_INVALIDDATA;
            cbp += cbp;
        }
    }''')
