/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Exercise the exact i686 tail selectors with cdecl stubs, without the SDK. */
extern volatile unsigned p3_mask, p3_selected;
extern void ff_h264_init_cabac_states(void *, void *);
extern int ff_h264_decode_mb_cabac(void *, void *);
extern void ff_h264_hl_decode_mb(void *, void *);
static unsigned a, b, result;

static void record(void *x, void *y, unsigned index)
{
    result = (x == &a && y == &b) ? index : 8;
}
void base_ff_h264_init_cabac_states(void *x, void *y) { record(x, y, 0); }
void test_ff_h264_init_cabac_states(void *x, void *y) { record(x, y, 1); }
int base_ff_h264_decode_mb_cabac(void *x, void *y) { record(x, y, 2); return 57; }
int test_ff_h264_decode_mb_cabac(void *x, void *y) { record(x, y, 3); return 58; }
void base_ff_h264_hl_decode_mb(void *x, void *y) { record(x, y, 4); }
void test_ff_h264_hl_decode_mb(void *x, void *y) { record(x, y, 5); }

int entry(void)
{
    for (unsigned i = 0; i < 65536; ++i) {
        unsigned mask = (i ^ (i >> 2)) & 3u;
        p3_mask = mask;
        p3_selected = 0;
        ff_h264_init_cabac_states(&a, &b);
        if (result != (mask & 1) || p3_selected != result) return 1;
        int rc = ff_h264_decode_mb_cabac(&a, &b);
        if (result != 2 + (mask & 1) || rc != 57 + (int)(mask & 1)) return 2;
        ff_h264_hl_decode_mb(&a, &b);
        if (result != 4 + (mask >> 1) || p3_selected != mask) return 3;
    }
    return 0;
}
