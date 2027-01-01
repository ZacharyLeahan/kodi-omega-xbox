# SPDX-License-Identifier: LGPL-2.1-or-later
from pathlib import Path
import vlc,sys
base=vlc.derive
here=Path(__file__).resolve().parent
def asmderive(text,mode):
    text=base(text,'short')
    helper=(here/'run.inc').read_text()
    key='static av_always_inline int mpeg4_decode_block_impl('
    assert text.count(key)==1
    text=text.replace(key,helper+'\n'+key)
    start=text.index('            UPDATE_CACHE(re, &h->gb);\n            if (prefix) {')
    end=text.index('            GET_RL_VLC(level, run, re, &h->gb, rl_vlc',start)
    text=text[:start]+'''            if (prefix) {
                const unsigned token = xbox_read_run(h->gb.buffer, &re_index, &i, block,
                                                      scan_table, prefix);
                if (token) {
                    level = (int16_t)(token >> 16);
                    goto store_coeff;
                }
            }
            UPDATE_CACHE(re, &h->gb);
'''+text[end:]
    return text
