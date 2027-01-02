// SPDX-License-Identifier: LGPL-2.1-or-later

#include "xbox_weight.h"
#include "uni4.inc"
// Layout read by run.py from an isolated xemu guest RAM snapshot.
static volatile struct {
  unsigned tag[3], pid, cases, pixels, bad, guards, hash, neg, done;
  char uts[390];
} result;
static unsigned char dst[16 * 1408 + 64], src[sizeof dst], ref[sizeof dst];
static unsigned state = 1337;
static unsigned rand8(void) {
  state = 1664525 * state + 1013904223;
  return state >> 24;
}
__attribute__((noinline)) void run(int bi, int w, int stride, int shift, int a,
                                   int b, int off, int align) {
  int h = 8, n = stride * h + 32;
  for (int i = 0; i < n; i++) {
    dst[i] = ref[i] = rand8();
    src[i] = rand8();
  }
  for (int y = 0; y < h; y++)
    for (int x = 0; x < w; x++) {
      int i = align + y * stride + x;
      int v =
          bi ? ((a * ref[i] + b * src[i] + (((off + 1) | 1) * (1 << shift))) >>
                (shift + 1))
             : (((a * ref[i] + ((1 << shift) >> 1)) >> shift) + off);
      ref[i] = v < 0 ? 0 : v > 255 ? 255 : v;
    }
  if (bi)
    xbox_bi(dst + align, src + align, stride, w, h, shift, a, b, off);
  else if (w == 4)
    uni4(dst + align, stride, h, shift, a, off);
  else
    xbox_uni(dst + align, stride, w, h, shift, a, off);
  for (int i = 0; i < n; i++) {
    int inside =
        i >= align && i < align + h * stride && (i - align) % stride < w;
    if (inside) {
      result.pixels++;
      result.hash = result.hash * 33 + dst[i];
    }
    if (dst[i] != ref[i]) {
      if (inside)
        result.bad++;
      else
        result.guards++;
    }
  }
  result.cases++;
}
void _start(void) {
  result.tag[0] = 0x58424f58;
  result.tag[1] = 0x4d4d5832;
  result.tag[2] = 0x46323634;
  unsigned pid;
  asm volatile("int $0x80" : "=a"(pid) : "a"(20) : "memory");
  result.pid = pid;
  asm volatile("int $0x80" : "=a"(pid) : "a"(122), "b"(result.uts) : "memory");
  for (int s = 1344; s <= 1408; s += 64)
    for (int w = 8; w <= 16; w += 8)
      for (int k = 0; k < 4; k++) {
        int al = 1 + k * 7;
        for (int j = 0; j < 8; j++) {
          int a = rand8() - 128;
          int b = rand8() - 128;
          run(0, w, s, j, a, 0, b, al);
          a = rand8() - 128;
          b = rand8() - 128;
          int c = rand8();
          int e = rand8();
          run(1, w, s, j, a, b, c + e - 256, al);
        }
        for (int j = 0; j <= 64; j += 16)
          run(1, w, s, 5, 64 - j, j, 0, al);
      }
  static const int weights[] = {-128, -63, -1, 0, 1, 63, 127, 128};
  static const int offsets[] = {-128, -1, 0, 1, 127};
  for (int s = 1344; s <= 1408; s += 64)
    for (int j = 0; j < 8; j++)
      for (int a = 0; a < 8; a++)
        for (int b = 0; b < 5; b++)
          for (int k = 0; k < 2; k++)
            run(0, 4, s, j, weights[a], 0, offsets[b], k ? 31 : 0);
  // Negative control after scoring the last block.
  dst[31] ^= 1;
  for (int i = 0; i < 1408 * 8 + 32; i++)
    result.neg += dst[i] != ref[i];
  result.done = 0xcafe733;
  for (;;)
    asm volatile("int $0x80" ::"a"(29) : "memory");
}
