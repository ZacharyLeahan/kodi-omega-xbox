// SPDX-License-Identifier: LGPL-2.1-or-later
// i686 gate/ABI test for the actual old and replacement translation units.
// The native chroma-only test stubs the luma calls. The model instead
// loads the XBE's own DSP tables and checks all three output planes.
#include "libavcodec/h264dec.h"
#include "libavcodec/mpegutils.h"
void no_chroma(H264ChromaContext *c, int bits) {}
const uint16_t ff_h264_mb_sizes[4] = {256,384,512,768};
void candidate_ff_h264_hl_decode_mb(const H264Context *, H264SliceContext *);

static H264Context h;
static H264SliceContext sl;
static H264ChromaContext scalar;
static AVCodecContext codec;
static AVFrame frame;
static SPS sps;
static PPS pps;
static uint32_t types[64];
static uint8_t lists[64];
enum { PITCH = 1408, ROWS = 64, N = PITCH * ROWS, C = N/4 };
static uint8_t src[2][N*2] __attribute__((aligned(32)));
static uint8_t y[N] __attribute__((aligned(32)));
static uint8_t dest[2][C*2] __attribute__((aligned(32)));
static uint8_t scratch[N] __attribute__((aligned(32)));
static uint8_t edge[N] __attribute__((aligned(32)));
static unsigned count_put, count_avg;

static void dummy_luma(uint8_t *d, const uint8_t *a, ptrdiff_t s) {}
static void dummy_weight(uint8_t *d, uint8_t *a, ptrdiff_t s, int n,
                         int log2, int w0, int w1, int offset) {}

static void merge(uint8_t *d, uint8_t *a, ptrdiff_t s, int n,
                  int log2, int w0, int w1, int offset)
{
    // Implicit weights only. Combine adjacent U and V scratch rows in
    // separate calls, as the real macroblock implementation does.
    for (int j = 0; j < n; ++j, d += s, a += s)
        for (int i = 0; i < 8; ++i) {
            int v = (d[i] * w0 + a[i] * w1 + 32) >> 6;
            d[i] = v < 0 ? 0 : v > 255 ? 255 : v;
        }
}

static void put(uint8_t *d, const uint8_t *a, ptrdiff_t s, int n, int x, int y)
{
    ++count_put;
    scalar.put_h264_chroma_pixels_tab[0](d, a, s, n, x, y);
}

static void avg(uint8_t *d, const uint8_t *a, ptrdiff_t s, int n, int x, int y)
{
    ++count_avg;
    scalar.avg_h264_chroma_pixels_tab[0](d, a, s, n, x, y);
}

static void emulate(uint8_t *d, const uint8_t *a, ptrdiff_t dst, ptrdiff_t src,
                    int bw, int bh, int x, int y, int w, int h)
{
    for (int j = 0; j < bh; ++j)
        for (int i = 0; i < bw; ++i) {
            int dx = x+i < 0 ? -x : x+i >= w ? w-1-x : i;
            int dy = y+j < 0 ? -y : y+j >= h ? h-1-y : j;
            d[j*dst+i] = a[dy*src+dx];
        }
}

static void initialize(void)
{
    sps.chroma_format_idc = 1;
    sps.bit_depth_luma = 8;
    h.avctx = &codec;
    h.ps.sps = &sps;
    h.ps.pps = &pps;
    h.cur_pic.f = &frame;
    h.cur_pic.mb_type = types;
    h.mb_width = 8;
    h.mb_height = 4;
    h.mb_stride = 9;
    h.chroma_y_shift = h.chroma_x_shift = 1;
    h.list_counts = lists;
    sl.h264 = &h;
    sl.qscale = 19;
    sl.edge_emu_buffer = edge;
    sl.bipred_scratchpad = scratch;
#ifndef LINKED_MODEL
    ff_h264chroma_init(&scalar, 8);
    h.h264chroma.put_h264_chroma_pixels_tab[0] = put;
    h.h264chroma.avg_h264_chroma_pixels_tab[0] = avg;
    h.vdsp.emulated_edge_mc = emulate;
    h.h264dsp.biweight_pixels_tab[0] = dummy_weight;
    h.h264dsp.biweight_pixels_tab[1] = merge;
    for (int i = 0; i < 16; ++i)
        for (int t = 0; t < 2; ++t) {
            h.h264qpel.put_h264_qpel_pixels_tab[t][i] = dummy_luma;
            h.h264qpel.avg_h264_qpel_pixels_tab[t][i] = dummy_luma;
        }
    unsigned seed = 733;
#endif
    for (int list = 0; list < 2; ++list) {
#ifndef LINKED_MODEL
        for (int i = 0; i < N*2; ++i) {
            seed = seed*1664525u + 1013904223u;
            src[list][i] = (uint8_t)(seed >> 24);
        }
#endif
        // Keep backing storage before all nominal starts for edge tests.
        sl.ref_list[list][0].data[0] = src[list] + PITCH*8;
        sl.ref_list[list][0].data[1] = src[list] + N + PITCH*8;
        sl.ref_list[list][0].data[2] = src[list] + N + C + PITCH*8;
    }
    frame.data[0] = y;
}

static void setup(int layout, int route, int direction, int p, int arm)
{
    sl.linesize = layout ? 1344 : 1408;
    sl.uvlinesize = sl.linesize / 2;
    int edge_block = route == 1, smaller = route == 2;
    sl.is_complex = route == 3;
    sl.mb_x = sl.mb_y = !edge_block;
    sl.mb_xy = sl.mb_x + sl.mb_y*h.mb_stride;
    sl.list_count = direction == 0 ? 1 : 2;
    types[sl.mb_xy] = (smaller ? MB_TYPE_16x8 : MB_TYPE_16x16)
        | (direction != 1 ? MB_TYPE_L0 : 0) | (direction != 0 ? MB_TYPE_L1 : 0);
    sl.pwt.use_weight = direction == 3 ? 2 : 0;
    sl.pwt.implicit_weight[0][0][sl.mb_y & 1] = 43;
    for (int list = 0; list < 2; ++list) {
        int phase = list ? (11*p+19)&63 : p;
        for (int i = 0; i < 40; ++i) {
            sl.mv_cache[list][i][0] = (phase&7) - 8*edge_block;
            sl.mv_cache[list][i][1] = (phase>>3) - 8*edge_block;
        }
    }
    frame.data[1] = dest[arm];
    frame.data[2] = dest[arm] + C;
}

#ifdef LINKED_MODEL
void **fixture(int route, int direction, int phase)
{
    static void *const addresses[] = {
        &h, &sl, &h.h264qpel, &h.h264chroma, &h.h264dsp, &h.vdsp,
        &src, &y, &dest, &scratch, &edge, (void*)N
    };
    initialize();
    setup(0, route, direction, phase, 0);
    return (void**)addresses;
}
#else
int verify(void)
{
    initialize();
    for (int layout = 0; layout < 2; ++layout) {
        for (int route = 0; route < 4; ++route) {
            for (int direction = 0; direction < 4; ++direction) {
                int both = direction >= 2, weighted = direction == 3;
                for (int p = 0; p < 64; ++p) {
                    int id = ((layout*4 + route)*4 + direction)*64 + p;
                    for (int arm = 0; arm < 2; ++arm) {
                        for (int i = 0; i < 2*C; ++i)
                            dest[arm][i] = (uint8_t)(i*5+id);
                        setup(layout, route, direction, p, arm);
                        count_put = count_avg = 0;
                        if (!arm)
                            ff_h264_hl_decode_mb(&h, &sl);
                        else
                            candidate_ff_h264_hl_decode_mb(&h, &sl);
                        int fp;
                        __asm__ volatile("fld1; fld1; faddp; fistpl %0" : "=m"(fp) :: "memory");
                        if (fp != 2) return 10000 + id;
                        unsigned units = route == 2 ? 4 : 2;
                        int hit = arm && !route;
                        if (count_put != (hit ? 0 : units*(1+weighted))) return 20000 + id;
                        if (count_avg != (both && !weighted && !(hit && HAS_AVG) ? units : 0))
                            return 30000 + id;
                    }
                    for (int i = 0; i < 2*C; ++i)
                        if (dest[0][i] != dest[1][i]) return 40000 + id;
                }
            }
        }
    }
    return 19;
}
#endif
