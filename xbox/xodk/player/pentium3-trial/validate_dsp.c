// SPDX-License-Identifier: LGPL-2.1-or-later
#define entry qpel
#include "validate.c"
#undef entry
#include "libavcodec/h264dsp.h"
void no_dsp(H264DSPContext* c, int d, int e) {}
void av_log(void* x, int y, const char* f, ...) {}
void abort() { __builtin_trap(); }
#define ALIGNED __attribute__((aligned(32)))
static int16_t sa[1024] ALIGNED, sb[1024] ALIGNED;
static uint8_t nz[128] ALIGNED;
static int off[48] ALIGNED;
int entry(void)
{
  H264DSPContext r = {0}, t = {0};
  ff_h264dsp_init(&r, 8, 1);
  ff_h264dsp_init_x86(&t, 8, 1);
  const int stride = 48;
  uint8_t *ap[] = {a, a + 1024}, *bp[] = {b, b + 1024};
  for (int i = 0; i < 48; i++)
    off[i] =
        ((i & 1) + 2 * ((i >> 2) & 1)) * 4 + (((i >> 1) & 1) + 2 * ((i >> 3) & 1)) * 4 * stride;
  for (int trial = 0; trial < 512; trial++)
  {
    for (int op = 0; op < 16; op++)
    {
      for (int i = 0; i < 2048; i++)
        a[i] = b[i] = (trial & 1) ? 100 + (random_byte() & 7) : random_byte();
      int dc = op == 2 || op == 3 || (op >= 4 && trial % 3 == 0);
      for (int i = 0; i < 1024; i++)
        sa[i] = sb[i] = (!dc || !(i % ((op == 3 || op == 5) ? 64 : 16))) ? random_byte() - 128 : 0;
      for (int i = 0; i < 128; i++)
        nz[i] = dc ? ((op == 6 || op == 7) ? 0 : 1) : 12;
      const int alpha = 1 + (random_byte() % 255), beta = 1 + (random_byte() % 18);
      int8_t tc[8];
      for (int i = 0; i < 8; i++)
        tc[i] = (random_byte() % 9) - (op < 12);
      for (int j = 0; j < 2; j++)
      {
        H264DSPContext* c = j ? &t : &r;
        int16_t* z = j ? sb : sa;
        uint8_t* p = j ? b : a;
        if (op >= 8)
          p += stride * 8 + 16;
        switch (op)
        {
        case 0:
          c->idct_add(p, z, stride);
          break;
        case 1:
          c->idct8_add(p, z, stride);
          break;
        case 2:
          c->idct_dc_add(p, z, stride);
          break;
        case 3:
          c->idct8_dc_add(p, z, stride);
          break;
        case 4:
          c->idct_add16(p, off, z, stride, nz);
          break;
        case 5:
          c->idct8_add4(p, off, z, stride, nz);
          break;
        case 6:
          c->idct_add16intra(p, off, z, stride, nz);
          break;
        case 7:
          c->idct_add8(j ? bp : ap, off, z, stride, nz);
          break;
        case 8:
          c->v_loop_filter_luma(p, stride, alpha, beta, tc);
          break;
        case 9:
          c->h_loop_filter_luma(p, stride, alpha, beta, tc);
          break;
        case 10:
          c->v_loop_filter_luma_intra(p, stride, alpha, beta);
          break;
        case 11:
          c->h_loop_filter_luma_intra(p, stride, alpha, beta);
          break;
        case 12:
          c->v_loop_filter_chroma(p, stride, alpha, beta, tc);
          break;
        case 13:
          c->h_loop_filter_chroma(p, stride, alpha, beta, tc);
          break;
        case 14:
          c->v_loop_filter_chroma_intra(p, stride, alpha, beta);
          break;
        case 15:
          c->h_loop_filter_chroma_intra(p, stride, alpha, beta);
          break;
        }
      }
      if (compare())
        return 10000 + op * 1000 + trial;
      for (int i = 0; i < 1024; i++)
        if (sa[i] != sb[i])
          return 50000 + op * 1000 + trial;
    }
  }
  return 19;
}
int ff_startcode_find_candidate_c(const uint8_t* p, int sz) { __builtin_trap(); }
