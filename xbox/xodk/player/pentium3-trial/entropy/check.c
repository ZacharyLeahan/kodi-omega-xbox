/* SPDX-License-Identifier: LGPL-2.1-or-later */
#include "cabac.h"
#include "h264dec.h"
#include "mpegutils.h"
#include <stddef.h>
#include <stdint.h>
#define DECL(n)                                                                                    \
  int n##bin(CABACContext*, uint8_t*, unsigned, int);                                              \
  void n##residual(H264Context*, H264SliceContext*, int16_t*, const uint8_t*, const uint32_t*,     \
                   unsigned);                                                                      \
  void n##caches(H264Context*, H264SliceContext*, int)
DECL(ref);
DECL(opt);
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
static void init(unsigned n)
{
  for (unsigned i = 0; i < sizeof(a.cabac_state); i++)
    a.cabac_state[i] = b.cabac_state[i] = byte() & 127;
  unsigned offset = (n * 373) % 60001;
  input[offset] &= 0xfd;
  ff_init_cabac_decoder(&a.cabac, input + offset, 5500);
  b.cabac = a.cabac;
}
static int bins(void)
{
  for (unsigned n = 0; n < 1024; n++)
  {
    init(n);
    for (unsigned i = 0; i < 2048; i++)
    {
      unsigned state = rand_u32() >> 22;
      unsigned mode = byte() & 3;
      int sign = -(int)(rand_u32() >> 10);
      int x = refbin(&a.cabac, a.cabac_state + state, mode, sign);
      int y = optbin(&b.cabac, b.cabac_state + state, mode, sign);
      if (x != y || a.cabac_state[state] != b.cabac_state[state])
        return 100 + mode;
      if (!equal(&a.cabac, &b.cabac, sizeof(a.cabac)))
        return 110 + mode;
    }
  }
  return 0;
}
static uint16_t ca, cb;
static uint32_t qmul[64];
static uint8_t scan[64];
static int16_t dest_a[128], dest_b[128];
static int residual(void)
{
  ha.cbp_table = &ca;
  hb.cbp_table = &cb;
  for (int n = 0; n < 65536; n++)
  {
    init(n);
    ca = cb = 0;
    a.mb_field_decoding_flag = b.mb_field_decoding_flag = (n >> 3) & 1;
    ha.pixel_shift = hb.pixel_shift = (n >> 4) & 1;
    for (int i = 0; i < 64; i++)
    {
      scan[i] = (i * 17 + n) & 63;
      qmul[i] = 1 + (rand_u32() >> 20);
    }
    refresidual(&ha, &a, dest_a, scan, qmul, n & 7);
    optresidual(&hb, &b, dest_b, scan, qmul, n & 7);
    if (!equal(dest_a, dest_b, sizeof(dest_a)))
      return 200 + (n & 7);
    if (!equal(&a.cabac, &b.cabac, sizeof(a.cabac)))
      return 210 + (n & 7);
    if (!equal(a.cabac_state, b.cabac_state, sizeof(a.cabac_state)))
      return 220 + (n & 7);
    if (!equal(a.non_zero_count_cache, b.non_zero_count_cache, sizeof(a.non_zero_count_cache)))
      return 230 + (n & 7);
    if (ca != cb)
      return 240 + (n & 7);
  }
  return 0;
}
int refcbp(H264SliceContext*);
int optcbp(H264SliceContext*);
static int patterns_check(void)
{
  for (unsigned n = 0; n < 256; n++)
  {
    init(n);
    for (unsigned k = 0; k < 256; k++)
    {
      a.left_cbp = b.left_cbp = byte() & 63;
      a.top_cbp = b.top_cbp = byte() & 63;
      if (refcbp(&a) != optcbp(&b))
        return 400;
      if (!equal(&a.cabac, &b.cabac, sizeof(a.cabac)) ||
          !equal(a.cabac_state, b.cabac_state, sizeof(a.cabac_state)))
        return 401;
    }
  }
  return 0;
}
#include "cachecheck.h"
int entry(void)
{
  for (unsigned i = 0; i < sizeof(input); i++)
    input[i] = byte();
  int code = bins();
  if (code)
    return code;
  code = residual();
  if (code)
    return code;
  code = caches();
  if (code)
    return code;
  code = patterns_check();
  return code ? code : 19;
}
