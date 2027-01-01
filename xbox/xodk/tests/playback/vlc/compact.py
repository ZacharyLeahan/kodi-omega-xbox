# SPDX-License-Identifier: LGPL-2.1-or-later
import sys,vlc,clean
def optimize(text,mode):
    width=mode[-2:]
    text=clean.clean(text,'clean'+width)
    left=text.index('            if (prefix) {')
    right=text.index('            GET_RL_VLC(level, run, re, &h->gb, rl_vlc',left)
    emit='''                const XboxVLC v = prefix[xbox_key(SHOW_UBITS(re, &h->gb, 13))];
                if (__builtin_expect(!v.bits, 0))
                    break;
                SKIP_COUNTER(re, &h->gb, v.bits);
                i += v.run;
                if (__builtin_expect(i > 62, 0)) {
                    level = v.level;
                    goto store_coeff;
                }
                block[scan_table[i]] = v.level;
'''
    if 'double' in mode:
        emit=emit.replace('                SKIP_COUNTER','                SKIP_BITS')+'''                {
                    const XboxVLC w = prefix[xbox_key(SHOW_UBITS(re, &h->gb, 13))];
                    if (__builtin_expect(!w.bits, 0)) {
                        UPDATE_CACHE(re, &h->gb);
                        break;
                    }
                    SKIP_COUNTER(re, &h->gb, w.bits);
                    i += w.run;
                    if (__builtin_expect(i > 62, 0)) {
                        level = w.level;
                        goto store_coeff;
                    }
                    block[scan_table[i]] = w.level;
                }
'''
    text=text[:left]+'''            while (prefix) {
'''+emit+'''                UPDATE_CACHE(re, &h->gb);
            }
'''+text[right:]
    if 'fixed' in mode:
        text=text.replace('        OPEN_READER(re, &h->gb);\n        for (;;) {\n            UPDATE_CACHE(re, &h->gb);\n            while (prefix) {','''        OPEN_READER(re, &h->gb);
        const uint8_t *const xbox_input = h->gb.buffer;
        for (;;) {
            re_cache = AV_RB32(xbox_input + (re_index >> 3)) << (re_index & 7);
            while (prefix) {''').replace('                UPDATE_CACHE(re, &h->gb);\n            }\n            GET_RL_VLC(level, run, re, &h->gb, rl_vlc','''                re_cache = AV_RB32(xbox_input + (re_index >> 3)) << (re_index & 7);
            }
            GET_RL_VLC(level, run, re, &h->gb, rl_vlc''')
    return text
