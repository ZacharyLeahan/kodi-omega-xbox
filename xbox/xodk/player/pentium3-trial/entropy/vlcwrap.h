/* SPDX-License-Identifier: LGPL-2.1-or-later */
#define CONCAT_I(a, b) a##b
#define CONCAT(a, b) CONCAT_I(a, b)
#define FN(f) CONCAT(API, f)
int FN(read_block)(const H264Context* h, H264SliceContext* sl, GetBitContext* gb, int16_t* out,
                   int n, const uint8_t* scan, const uint32_t* qmul, int max_coeff)
{
  return decode_residual(h, sl, gb, out, n, scan, qmul, max_coeff);
}
void FN(caches)(H264Context* h, H264SliceContext* sl, int mb_type)
{
  fill_decode_neighbors(h, sl, mb_type);
  fill_decode_caches(h, sl, mb_type);
}
void FN(rows)(H264Context* h, H264SliceContext* sl, int mb_type, uint32_t bits)
{
  fill_rectangle(sl->mv_cache[0][scan8[0]], 4, 4, 8, bits, 4);
  fill_rectangle(sl->mv_cache[1][scan8[0] + 16], 4, 2, 8, ~bits, 4);
  write_back_motion(h, sl, mb_type);
}
