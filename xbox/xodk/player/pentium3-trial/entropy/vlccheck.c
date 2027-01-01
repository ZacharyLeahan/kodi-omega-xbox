/* SPDX-License-Identifier: LGPL-2.1-or-later */
#include "cabac.h"
#include "h264dec.h"
#include "mpegutils.h"
#include <stddef.h>
#include <stdint.h>
void* memset(void* d, int x, size_t n)
{
  volatile uint8_t* o = d;
  while (n--)
    *o++ = x;
  return d;
}
void* memcpy(void* d, const void* s, size_t n)
{
  volatile uint8_t* o = d;
  const uint8_t* i = s;
  while (n--)
    *o++ = *i++;
  return d;
}
static int equal(const void* lv, const void* rv, size_t n)
{
  const uint8_t *l = lv, *r = rv;
  for (size_t i = 0; i < n; i++)
    if (l[i] != r[i])
      return 0;
  return 1;
}
static unsigned rng = 0x6f1e7491;
static unsigned rand_u32(void)
{
  rng = rng * 1664525u + 1013904223u;
  return rng;
}
static unsigned byte(void) { return rand_u32() >> 24; }
static H264SliceContext a, b;
static H264Context ha, hb;
static uint8_t input[65536 + 64];
#define DECL(n)                                                                                    \
  void n##caches(H264Context*, H264SliceContext*, int);                                            \
  void n##init(void);                                                                              \
  int n##read_block(const H264Context*, H264SliceContext*, GetBitContext*, int16_t*, int,          \
                    const uint8_t*, const uint32_t*, int)
DECL(ref);
DECL(opt);
#include "cachecheck.h"
static int16_t out1[128], out2[128];
static uint8_t scan[128];
static uint32_t qmul[64];
int entry(void)
{
  refinit();
  optinit();
  int cache_result = caches();
  if (cache_result)
    return cache_result;
  for (unsigned i = 0; i < sizeof(input); i++)
    input[i] = byte();
  for (int i = 0; i < 128; i++)
    scan[i] = (i * 13) & 63;
  for (int i = 0; i < 64; i++)
    qmul[i] = 1 + (rand_u32() >> 18);
  for (int prefix = 0; prefix < 256; prefix++)
    for (int count = 0; count <= 16; count++)
      for (int shift = 0; shift < 8; shift++)
        for (int kind = 0; kind < 3; kind++)
          for (int pixel = 0; pixel <= 1; pixel++)
          {
            int n = kind == 2 ? LUMA_DC_BLOCK_INDEX : 1;
            int max = kind == 1 ? 15 : 16;
            int idx = scan8[kind == 2 ? 0 : n];
            a.non_zero_count_cache[idx - 1] = b.non_zero_count_cache[idx - 1] = count;
            a.non_zero_count_cache[idx - 8] = b.non_zero_count_cache[idx - 8] = count;
            unsigned offset = rand_u32() % 62000;
            uint8_t* buf = input + offset;
            buf[0] = (buf[0] & ~(255 >> shift)) | (prefix >> shift);
            buf[1] = (buf[1] & (255 >> shift)) | (prefix << (8 - shift));
            GetBitContext g1 = {buf, shift, 2048 * 8, 2048 * 8 + 8}, g2 = g1;
            ha.pixel_shift = hb.pixel_shift = pixel;
            const uint32_t* q = kind == 2 ? 0 : qmul;
            int ret1 = refread_block(&ha, &a, &g1, out1, n, scan + 48, q, max);
            int ret2 = optread_block(&hb, &b, &g2, out2, n, scan + 48, q, max);
            if (ret1 != ret2)
              return 501;
            if (g1.index != g2.index)
              return 502;
            if (!equal(out1, out2, sizeof(out1)))
              return 503;
            if (!equal(a.non_zero_count_cache, b.non_zero_count_cache,
                       sizeof(a.non_zero_count_cache)))
              return 504;
          }
  return 19;
}
