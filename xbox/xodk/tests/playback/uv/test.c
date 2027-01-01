// SPDX-License-Identifier: LGPL-2.1-or-later
// Independent reference on the same 32-bit ABI. Compare both full planes,
// including untouched guard rows, and run x87 immediately after each call.
#include "libavcodec/h264chroma.h"
#include "paired.h"
void no_chroma(H264ChromaContext *c, int bits) {}
enum { N = 16 * 768 };
static uint8_t input[2][N] __attribute__((aligned(32)));
static uint8_t actual[2][N] __attribute__((aligned(32)));
static uint8_t expected[2][N] __attribute__((aligned(32)));
static uint8_t saved[2][N] __attribute__((aligned(32)));
static unsigned random_state = 733;
static unsigned random_byte(void)
{
    random_state = random_state * 1664525u + 1013904223u;
    return random_state >> 24;
}

int verify(void)
{
    H264ChromaContext c;
    ff_h264chroma_init(&c, 8);
    for (int run = 0; run < 128; ++run) {
        const int steps[] = {320, 336, 640, 672, 704, 720, 736, 768};
        int stride = steps[run % 8];
        int start = 64 + ((run & 8) ? 10 : 1) * stride;
        for (int plane = 0; plane < 2; ++plane) {
            for (int i = 0; i < N; ++i) {
                int bit = ((i / stride) % 2) * 2 + (i & 1);
                int v = run < 16 ? (255 * (((run >> bit) ^ plane) & 1)) :
                        run < 32 ? ((random_byte() & 1) * 255) : random_byte();
                input[plane][i] = saved[plane][i] = v;
                actual[plane][i] = expected[plane][i] = random_byte();
            }
        }
        if (run & 8)
            stride = -stride;
        const int du = start + (run & 15), dv = start + ((run * 3) & 31);
        const int su = start + (run & 31), sv = start + ((run * 5) & 63);
        for (int op = 0; op < 2; ++op) {
            const h264_chroma_mc_func ref = op ? c.avg_h264_chroma_pixels_tab[0] :
                                                   c.put_h264_chroma_pixels_tab[0];
            for (int p = 0; p < 64; ++p) {
                volatile int vx = p & 7, vy = p >> 3;
                const int x = vx & 7, y = vy & 7;
                if (op)
                    uv_avg(actual[0] + du, actual[1] + dv, input[0] + su, input[1] + sv, stride, x, y);
                else
                    uv_put(actual[0] + du, actual[1] + dv, input[0] + su, input[1] + sv, stride, x, y);
                int fp;
                __asm__ volatile("fld1; fld1; faddp; fistpl %0" : "=m"(fp) :: "memory");
                if (fp != 2)
                    return 50000 + p;
                ref(expected[0] + du, saved[0] + su, stride, 8, x, y);
                ref(expected[1] + dv, saved[1] + sv, stride, 8, x, y);
                for (int plane = 0; plane < 2; ++plane)
                    for (int i = 0; i < N; i += 4)
                        if (*(const uint32_t*)(actual[plane]+i) != *(const uint32_t*)(expected[plane]+i) ||
                            *(const uint32_t*)(input[plane]+i) != *(const uint32_t*)(saved[plane]+i))
                            return 100000 + run*1000 + op*100 + p;
            }
        }
    }
    return 19;
}
