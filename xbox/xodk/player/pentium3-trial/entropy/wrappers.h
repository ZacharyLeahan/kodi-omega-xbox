/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Compare a standalone x86 FFmpeg CABAC object against the scalar path.
 * Test wrappers are only compiled in the host corpus, never the Xbox object.
 */
#define CONCAT_I(a, b) a##b
#define CONCAT(a, b) CONCAT_I(a, b)
#define FN(f) CONCAT(API, f)
__attribute__((force_align_arg_pointer)) int FN(bin)(CABACContext* c, uint8_t* state, unsigned mode,
                                                     int sign)
{
  switch (mode)
  {
  case 0:
    return get_cabac(c, state);
  case 1:
    return get_cabac_noinline(c, state);
  case 2:
    return get_cabac_bypass(c);
  case 3:
    return get_cabac_bypass_sign(c, sign);
  }
  return -2;
}
__attribute__((force_align_arg_pointer)) void FN(residual)(H264Context* h, H264SliceContext* sl,
                                                           int16_t* out, const uint8_t* scan,
                                                           const uint32_t* qmul, unsigned kind)
{
  switch (kind)
  {
  case 0:
    decode_cabac_residual_dc_internal(h, sl, out, 0, LUMA_DC_BLOCK_INDEX, scan, 16);
    break;
  case 1:
    decode_cabac_residual_nondc_internal(h, sl, out, 1, 1, scan, qmul, 15);
    break;
  case 2:
    decode_cabac_residual_nondc_internal(h, sl, out, 2, 2, scan, qmul, 16);
    break;
  case 3:
    decode_cabac_residual_dc_internal(h, sl, out, 3, CHROMA_DC_BLOCK_INDEX, scan, 4);
    break;
  case 4:
    decode_cabac_residual_nondc_internal(h, sl, out, 4, 16, scan, qmul, 15);
    break;
  case 5:
    decode_cabac_residual_nondc_internal(h, sl, out, 5, 4, scan, qmul, 64);
    break;
  case 6:
    decode_cabac_residual_dc_internal_422(h, sl, out, 3, CHROMA_DC_BLOCK_INDEX + 1, scan, 8);
    break;
  case 7:
    decode_cabac_residual_nondc_internal(h, sl, out, 13, 32, scan, qmul, 64);
    break;
  }
}
__attribute__((force_align_arg_pointer)) void FN(caches)(H264Context* h, H264SliceContext* sl,
                                                         int mb_type)
{
  fill_decode_neighbors(h, sl, mb_type);
  fill_decode_caches(h, sl, mb_type);
}
__attribute__((force_align_arg_pointer)) void FN(rows)(H264Context* h, H264SliceContext* sl,
                                                       int mb_type, uint32_t bits)
{
  fill_rectangle(sl->mv_cache[0][scan8[0]], 4, 4, 8, bits, 4);
  fill_rectangle(sl->mv_cache[1][scan8[0] + 16], 4, 2, 8, ~bits, 4);
  write_back_motion(h, sl, mb_type);
}
__attribute__((force_align_arg_pointer)) int FN(cbp)(H264SliceContext* sl)
{
  const int luma = decode_cabac_mb_cbp_luma(sl);
  return luma | (decode_cabac_mb_cbp_chroma(sl) << 4);
}
