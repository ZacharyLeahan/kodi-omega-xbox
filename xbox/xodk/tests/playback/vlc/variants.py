# SPDX-License-Identifier: LGPL-2.1-or-later
"""Expand the signed-prefix reader with two optional alternatives."""
from vlc import derive
from pathlib import Path
def extend(text,mode):
    text=derive(text,'long' if mode in ('packed13','dual13') else 'short')
    text=text.replace('const XboxVLC *const prefix = q < 32 ? xbox_vlc[q] : NULL;', '''if (q >= 32)
            return AVERROR_INVALIDDATA;
        const XboxVLC *const prefix = xbox_vlc[q];''')
    text=text.replace('int n, const XboxVLC *prefix)\n{\n    return mpeg4_decode_block_impl(ctx,block,n,1,0,0,0,prefix);','''int n, const XboxVLC prefix[static 1])
{
    return mpeg4_decode_block_impl(ctx,block,n,1,0,0,0,prefix);''')
    if mode.startswith('dual'):
        text=text.replace('    int16_t level;\n} XboxVLC;','''    int16_t level;
    uint8_t back;
    int16_t first;
} XboxVLC;''')
        old='            v->level = sign ? -e->level : e->level;'
        assert text.count(old)==1
        text=text.replace(old,old+'''
            v->first = v->level;
            v->back = 0;
            if (v->run < 192 && v->bits <= 7) {
                // Only merge when both VLCs and signs are determined by
                // the top ten bits. Never cross a block boundary.
                unsigned next = (key << v->bits) & 8191;
                const RL_VLC_ELEM *e2 = t + (next >> 4);
                if (e2->level && e2->run && e2->run < 192 &&
                    e2->len8 > 0 && v->bits + e2->len8 + 1 <= 10) {
                    v->back = e2->run;
                    v->run += e2->run;
                    v->bits += e2->len8 + 1;
                    v->level = ((next >> (12 - e2->len8)) & 1) ?
                               -e2->level : e2->level;
                }
            }''')
        old='''                if (v.bits) {
                    SKIP_COUNTER(re, &h->gb, v.bits);
                    i += v.run;
                    level = v.level;
                    goto store_coeff;
                }'''
        assert text.count(old)==1
        text=text.replace(old,'''                if (v.bits) {
                    if (i + v.run <= 62) {
                        // A single-token entry repeats the same write.
                        // Keeping both writes avoids a data-dependent branch.
                        SKIP_COUNTER(re, &h->gb, v.bits);
                        i += v.run;
                        block[scan_table[i-v.back]] = v.first;
                        block[scan_table[i]] = v.level;
                        continue;
                    }
                    // A malformed pair crossing the end runs unmodified
                    // through the stock single-token reader and checks.
                    if (!v.back) {
                        SKIP_COUNTER(re, &h->gb, v.bits);
                        i += v.run;
                        level = v.level;
                        goto store_coeff;
                    }
                }''')
    elif mode.startswith('packed'):
        old='''                const XboxVLC v = prefix[xbox_key(SHOW_UBITS(re, &h->gb, 13))];
                if (v.bits) {
                    SKIP_COUNTER(re, &h->gb, v.bits);
                    i += v.run;
                    level = v.level;
                    goto store_coeff;
                }'''
        assert text.count(old)==1
        text=text.replace(old,'''                uint32_t token;
                memcpy(&token, prefix+xbox_key(SHOW_UBITS(re,&h->gb,13)), sizeof(token));
                __asm__("" : "+r"(token));
                if (token) {
                    SKIP_COUNTER(re, &h->gb, token & 255);
                    i += (token >> 8) & 255;
                    level = (int16_t)(token >> 16);
                    goto store_coeff;
                }''')
    return text
