/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Test-only reference. Walk the original codebook, independent of the
 * transformed VLC lookup and the decoder's bit cache. */
static XboxVLC xbox_codebook(int q, unsigned key)
{
    const RLTable *book = q == 32 ? &ff_mpeg4_rl_intra : &ff_h263_rl_inter;
    for (int n = 0; n < book->n; ++n) {
        unsigned bits = book->table_vlc[n][1];
        if (!bits || bits >= 13 || (key >> (13 - bits)) != book->table_vlc[n][0])
            continue;
        int value = book->table_level[n];
        if (q > 0 && q < 32)
            value = value * q * 2 + ((q - 1) | 1);
        if ((key >> (12 - bits)) & 1)
            value = -value;
        XboxVLC v = {0};
        v.level = value;
        v.bits = bits + 1;
        v.run = book->table_run[n] + 1 + (n >= book->last ? 192 : 0);
        return v;
    }
    return (XboxVLC){0};
}
int omega_check_vlc(void)
{
    int hits = 0;
    for (unsigned q = 0; q < sizeof(xbox_vlc)/sizeof(xbox_vlc[0]); ++q) {
        for (unsigned key = 0; key < 8192; ++key) {
#ifdef OMEGA_WIDE
            XboxVLC v = xbox_vlc[q][key >> 3];
            if (!v.bits && key < 512)
                v = xbox_vlc[q][1024 + key];
#else
            const XboxVLC v = xbox_vlc[q][xbox_key(key)];
#endif
            const XboxVLC expected = xbox_codebook(q,key);
            if (!v.bits) {
                if (expected.bits && expected.bits <= OMEGA_MIN_BITS) return -1;
                continue;
            }
            ++hits;
#ifdef OMEGA_DUAL
            if (v.back) {
                const XboxVLC next = xbox_codebook(q,(key << expected.bits)&8191);
                if (!expected.bits || expected.run >= 192 || !next.bits || next.run >= 192 ||
                    expected.level != v.first || next.level != v.level || next.run != v.back ||
                    expected.bits + next.bits != v.bits || expected.run + next.run != v.run ||
                    v.bits > 10)
                    return -2;
                continue;
            }
            if (v.first != v.level) return -3;
#endif
            if (expected.bits != v.bits || expected.run != v.run || expected.level != v.level)
                return -4;
        }
    }
    return hits > 0 ? 0 : -5;
}
