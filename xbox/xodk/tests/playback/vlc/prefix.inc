/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Derive signed level/run/bit-length entries from the original FFmpeg
 * inter VLC tables. Read-only after mpeg4_init_static() returns. */
typedef struct XboxVLC {
    uint8_t bits, run;
    int16_t level;
} XboxVLC;
#define XBOX_VLC_SLOTS (XBOX_LONG ? 1536 : 1024)
static XboxVLC xbox_vlc[32][XBOX_VLC_SLOTS];

static av_always_inline unsigned xbox_key(unsigned bits)
{
    if (!XBOX_LONG)
        return bits >> 3;
    return bits < 512 ? bits : 512 + (bits >> 3);
}

static av_cold void xbox_init_vlc(void)
{
    for (int q = 0; q < 32; ++q) {
        const RL_VLC_ELEM *const t = ff_h263_rl_inter.rl_vlc[q];
        if (!t)
            continue;
        for (unsigned key = 0; key < 8192; ++key) {
            const RL_VLC_ELEM *e = t + (key >> 4);
            unsigned consumed = 0;
            if (XBOX_LONG && key < 512 && e->len8 < 0 && e->len8 >= -3) {
                unsigned next = -e->len8;
                unsigned index = (key & 15u) >> (4 - next);
                e = t + e->level + index;
                consumed = 9;
            }
            if (e->len8 <= 0 || !e->level || !e->run)
                continue;  // illegal, escape and slow entries remain zero
            consumed += e->len8;
            if (consumed >= 13)
                continue;
            const int sign = (key >> (12 - consumed)) & 1;
            XboxVLC *v = &xbox_vlc[q][xbox_key(key)];
            v->bits = consumed + 1;
            v->run = e->run;
            v->level = sign ? -e->level : e->level;
        }
    }
}
