/* SPDX-License-Identifier: LGPL-2.1-or-later */
#include "h264data.h"
void refrows(H264Context*, H264SliceContext*, int, uint32_t);
void optrows(H264Context*, H264SliceContext*, int, uint32_t);
static H264Context hc;
static SPS sps;
static PPS pps;
enum
{
  N = 64,
  Stride = 8,
  Width = 7
};
static uint32_t types[N], mb2b[N], mb2br[N];
static uint16_t slices[N], patterns[N];
static uint8_t nnz[N][48];
static int8_t modes[N * 8];
struct output
{
  int16_t mv[2][N * 16][2] __attribute__((aligned(16)));
  uint8_t mvd[2][N * 8][2] __attribute__((aligned(16)));
  uint8_t direct[4 * N];
  int8_t ref[2][4 * N];
};
static struct output o1, o2;
static void setup(H264Context* h, H264SliceContext* sl, struct output* o)
{
  h->ps.sps = &sps;
  h->ps.pps = &pps;
  h->mb_stride = Stride;
  h->mb_width = Width;
  h->mb_height = 8;
  h->b_stride = Width * 4;
  h->mb2b_xy = mb2b;
  h->mb2br_xy = mb2br;
  h->cur_pic.mb_type = types;
  h->slice_table = slices;
  h->non_zero_count = nnz;
  h->cbp_table = patterns;
  h->direct_table = o->direct;
  for (int l = 0; l < 2; l++)
  {
    h->cur_pic.motion_val[l] = o->mv[l];
    h->cur_pic.ref_index[l] = o->ref[l];
    sl->mvd_table[l] = o->mvd[l];
  }
  sl->mb_x = 3;
  sl->mb_y = 3;
  sl->mb_xy = 3 + 3 * Stride;
  sl->intra4x4_pred_mode = modes;
  sl->slice_num = 1;
}
static int mbcode(void)
{
  static const unsigned entries[] = {MB_TYPE_16x16 | MB_TYPE_L0,
                                     MB_TYPE_16x16 | MB_TYPE_L1,
                                     MB_TYPE_16x16 | MB_TYPE_L0L1,
                                     MB_TYPE_16x8 | MB_TYPE_L0L1,
                                     MB_TYPE_8x16 | MB_TYPE_L0L1,
                                     MB_TYPE_8x8 | MB_TYPE_L0L1,
                                     MB_TYPE_DIRECT2 | MB_TYPE_L0L1,
                                     MB_TYPE_DIRECT2 | MB_TYPE_L0L1 | MB_TYPE_SKIP,
                                     MB_TYPE_INTRA4x4,
                                     MB_TYPE_INTRA16x16,
                                     MB_TYPE_INTRA_PCM,
                                     MB_TYPE_16x8 | MB_TYPE_L0,
                                     MB_TYPE_8x8 | MB_TYPE_L1,
                                     MB_TYPE_16x16 | MB_TYPE_L0 | MB_TYPE_SKIP,
                                     MB_TYPE_8x8 | MB_TYPE_L0,
                                     MB_TYPE_8x16 | MB_TYPE_L1};
  return entries[byte() & 15] | ((byte() & 1) ? MB_TYPE_8x8DCT : 0);
}
static void prepare_caches(void)
{
  for (unsigned i = 0; i < sizeof(o1); i++)
    ((uint8_t*)&o1)[i] = ((uint8_t*)&o2)[i] = byte();
  for (int i = 0; i < N; i++)
  {
    mb2b[i] = 4 * (i % Stride) + 16 * Width * (i / Stride);
    mb2br[i] = 8 * (i % (2 * Stride));
    for (int j = 0; j < 48; j++)
      nnz[i][j] = byte() & 63;
    for (int j = 0; j < 8; j++)
      modes[i * 8 + j] = byte() % 9;
    patterns[i] = rand_u32() & 0x7ff;
  }
  setup(&ha, &a, &o1);
  setup(&hb, &b, &o2);
}
static int caches(void)
{
  prepare_caches();
  for (unsigned i = 0; i < 32768; i++)
  {
    int mixed = i % 7 == 0;
    int field = mixed && (byte() & 1);
    a.mb_field_decoding_flag = b.mb_field_decoding_flag = field;
    ha.mb_aff_frame = hb.mb_aff_frame = mixed;
    a.list_count = b.list_count = 1 + (byte() & 1);
    a.slice_type_nos = b.slice_type_nos = a.list_count == 2 ? AV_PICTURE_TYPE_B : AV_PICTURE_TYPE_P;
    a.direct_spatial_mv_pred = b.direct_spatial_mv_pred = byte() & 1;
    sps.chroma_format_idc = i % 13 ? 1 : 2 + (byte() & 1);
    ha.chroma_y_shift = hb.chroma_y_shift = sps.chroma_format_idc == 1;
    pps.constrained_intra_pred = byte() & 1;
    for (int j = 0; j < N; j++)
    {
      types[j] = mbcode() | ((mixed && (byte() & 1)) ? MB_TYPE_INTERLACED : 0);
      slices[j] = (byte() & 7) != 0;
    }
    int mb = mbcode() | (field ? MB_TYPE_INTERLACED : 0);
    refcaches(&ha, &a, mb);
    optcaches(&hb, &b, mb);
#define SAME(x) equal(&a.x, &b.x, sizeof(a.x))
    if (!SAME(non_zero_count_cache))
      return 300;
    if (!SAME(top_cbp) || !SAME(left_cbp))
      return 301;
    if (!SAME(ref_cache) || !SAME(mv_cache) || !SAME(mvd_cache))
      return 302;
    if (!SAME(direct_cache) || !SAME(neighbor_transform_size))
      return 303;
    if (!SAME(intra4x4_pred_mode_cache) || !SAME(left_samples_available) ||
        !SAME(top_samples_available) || !SAME(topright_samples_available) ||
        !SAME(topleft_samples_available))
      return 304;
    uint32_t bits = rand_u32();
    refrows(&ha, &a, mb, bits);
    optrows(&hb, &b, mb, bits);
    if (!SAME(mv_cache))
      return 305;
    if (!equal(&o1, &o2, sizeof(o1)))
      return 306;
#undef SAME
  }
  return 0;
}
