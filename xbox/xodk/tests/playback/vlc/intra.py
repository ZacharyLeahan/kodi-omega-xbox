# SPDX-License-Identifier: LGPL-2.1-or-later
from pathlib import Path
import vlc,pipe,sys
def allblocks(text,mode):
    base=mode.removesuffix('all')
    text=pipe.newtext(text,base)
    for old,new in [
        ('static XboxVLC xbox_vlc[32]', 'static XboxVLC xbox_vlc[33]'),
        ('for (int q = 0; q < 32; ++q) {\n        const RL_VLC_ELEM *const t = ff_h263_rl_inter.rl_vlc[q];', '''for (int q = 0; q < 33; ++q) {
        const RL_VLC_ELEM *const t = q == 32 ? ff_mpeg4_rl_intra.rl_vlc[0] :
                                              ff_h263_rl_inter.rl_vlc[q];'''),
        ('return mpeg4_decode_block_impl(ctx,block,n,coded,intra,use_intra_dc_vlc,rvlc,NULL);','''return mpeg4_decode_block_impl(ctx,block,n,coded,intra,use_intra_dc_vlc,rvlc,
                                   intra && !rvlc ? xbox_vlc[32] : NULL);''')]:
        assert text.count(old)==1,old
        text=text.replace(old,new)
    return text
