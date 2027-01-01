// SPDX-License-Identifier: LGPL-2.1-or-later
#include "libavcodec/h264chroma.h"
#include "libavcodec/h264qpel.h"
#include <stddef.h>
#include <stdint.h>
void no_qpel(H264QpelContext* c, int b) {}
void no_chroma(H264ChromaContext* c, int b) {}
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
static uint8_t s[2048] __attribute__((aligned(32))), a[2048] __attribute__((aligned(32))),
    b[2048] __attribute__((aligned(32)));
static unsigned rnd = 1;
static int random_byte(void)
{
  rnd = rnd * 1664525u + 1013904223u;
  return rnd >> 24;
}
static int compare(void)
{
  for (int i = 0; i < 2048; i++)
    if (a[i] != b[i])
      return 1;
  return 0;
}
int entry(void)
{
  H264QpelContext orig, dsp;
  H264ChromaContext o2, d2;
  ff_h264qpel_init(&orig, 8);
  ff_h264chroma_init(&o2, 8);
  ff_h264qpel_init_x86(&dsp, 8);
  ff_h264chroma_init_x86(&d2, 8);
  for (int trial = 0; trial < 256; trial++)
  {
    for (int i = 0; i < 2048; i++)
      s[i] = (trial & 1) ? random_byte() : ((random_byte() & 1) * 255);
    const int stride = 32 + (trial % 2) * 16;
    for (int mode = 0; mode < 2; mode++)
      for (int k = 0; k < 3; k++)
      {
        for (int phase = 0; phase < 16; phase++)
        {
          memset(a, trial, sizeof(a));
          memset(b, trial, sizeof(b));
          const uint8_t* p = s + stride * 5 + 4 + trial % 8;
          (mode ? orig.avg_h264_qpel_pixels_tab
                : orig.put_h264_qpel_pixels_tab)[k][phase](a + 32, p, stride);
          (mode ? dsp.avg_h264_qpel_pixels_tab : dsp.put_h264_qpel_pixels_tab)[k][phase](b + 32, p,
                                                                                         stride);
          if (compare())
            return 1000 + mode * 100 + k * 20 + phase;
        }
        for (int phase = 0; phase < 64; phase++)
        {
          memset(a, trial, sizeof(a));
          memset(b, trial, sizeof(b));
          int h = 8 >> k;
          if (trial % 3 == 1 && h < 8)
            h *= 2;
          if (trial % 3 == 2 && h > 2)
            h /= 2;
          (mode ? o2.avg_h264_chroma_pixels_tab : o2.put_h264_chroma_pixels_tab)[k](
              a + 32, s + trial % 8, stride, h, phase % 8, phase / 8);
          (mode ? d2.avg_h264_chroma_pixels_tab : d2.put_h264_chroma_pixels_tab)[k](
              b + 32, s + trial % 8, stride, h, phase % 8, phase / 8);
          if (compare())
            return 2000 + mode * 1000 + k * 100 + phase;
        }
      }
  }
  return 19;
}
