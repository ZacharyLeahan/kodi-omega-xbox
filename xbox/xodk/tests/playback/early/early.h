/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Single-decoder diagnostic. The mask is immutable during each pass. */
#ifndef XBOX_EARLY_H
#define XBOX_EARLY_H
extern unsigned p3_mask, p3_selected;
void xb_early(const H264Context *, const H264SliceContext *, unsigned);

/* No residual work follows a skip. Mode five deliberately keeps only the
 * historical predictor for those blocks. Other early arms cover both. */
#define XB_INTER(h,s,t) do { if (p3_mask >= 2) xb_early(h,s,t); } while (0)
#define XB_SKIP(h,s,t) do { if ((p3_mask - 2u) < 3u) xb_early(h,s,t); } while (0)
#endif
