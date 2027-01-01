# SPDX-License-Identifier: LGPL-2.1-or-later
"""Signed C VLC cache with bit-width controlled by the generated recipe."""
import pathlib,sys,vlc
from vlc import derive
def clean(text,mode):
    n=int(mode[-2:])
    assert n in (9,10,11,12,13)
    text=derive(text,'short')
    for a,b in [
        ('#define XBOX_LONG 0','#define XBOX_BITS '+str(n)),
        ('#define XBOX_VLC_SLOTS (XBOX_LONG ? 1536 : 1024)','#define XBOX_VLC_SLOTS (1u << XBOX_BITS)'),
        ('static XboxVLC xbox_vlc[32]', 'static XboxVLC xbox_vlc[33]'),
        ('for (int q = 0; q < 32; ++q) {\n        const RL_VLC_ELEM *const t = ff_h263_rl_inter.rl_vlc[q];', '''for (int q = 0; q < 33; ++q) {
        const RL_VLC_ELEM *const t = q == 32 ? ff_mpeg4_rl_intra.rl_vlc[0] :
                                              ff_h263_rl_inter.rl_vlc[q];'''),
        ('return mpeg4_decode_block_impl(ctx,block,n,coded,intra,use_intra_dc_vlc,rvlc,NULL);','''return mpeg4_decode_block_impl(ctx,block,n,coded,intra,use_intra_dc_vlc,rvlc,
                                  intra && !rvlc ? xbox_vlc[32] : NULL);'''),
        ('    if (!XBOX_LONG)\n        return bits >> 3;\n    return bits < 512 ? bits : 512 + (bits >> 3);','    return bits >> (13 - XBOX_BITS);'),
        ('for (unsigned key = 0; key < 8192; ++key)', 'for (unsigned key = 0; key < 8192; key += 1u << (13 - XBOX_BITS))'),
        ('if (XBOX_LONG && key < 512 && e->len8 < 0 && e->len8 >= -3)', 'if (XBOX_BITS > 10 && e->len8 < 0 && e->len8 >= -3)'),
        ('if (consumed >= 13)','if (consumed >= XBOX_BITS)'),
        ('int n, const XboxVLC *prefix)\n{\n    return mpeg4_decode_block_impl(ctx,block,n,1,0,0,0,prefix);','''int n, const XboxVLC prefix[static 1])
{
    return mpeg4_decode_block_impl(ctx,block,n,1,0,0,0,prefix);'''),
        ('const XboxVLC *const prefix = q < 32 ? xbox_vlc[q] : NULL;', '''if (q >= 32)
            return AVERROR_INVALIDDATA;
        const XboxVLC *const prefix = xbox_vlc[q];''')]:
        assert text.count(a)==1,a
        text=text.replace(a,b)
    return text
