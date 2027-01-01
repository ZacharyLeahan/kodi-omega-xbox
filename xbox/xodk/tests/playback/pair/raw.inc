        // SPDX-License-Identifier: LGPL-2.1-or-later
        // A checked integer predictor already contains the exact Y, Cb and Cr
        // bytes the put kernels would copy into bipred scratch. Blend directly
        // from its immutable reference, leaving the fractional predictor and
        // all rounding, saturation, residuals and filtering in FFmpeg.
        int swap = 0;
        H264Ref *raw = NULL;
        int mx = 0, my = 0;
        if (!pixel_shift && chroma_idc == 1 && sl->pwt.use_weight == 2 &&
            !sl->is_complex && !MB_FIELD(sl) && !FRAME_MBAFF(h) &&
            (unsigned)refn0 < sl->ref_count[0] && (unsigned)refn1 < sl->ref_count[1]) {
            const int k = scan8[n];
            const int side = !((sl->mv_cache[1][k][0] | sl->mv_cache[1][k][1]) & 7);
            mx = sl->mv_cache[side][k][0] + x_offset * 8;
            my = sl->mv_cache[side][k][1] + y_offset * 8;
            if (!((mx | my) & 7) && mx >= 0 && my >= 0 &&
                mx <= (h->mb_width - 1) * 64 && my <= (h->mb_height - 1) * 64) {
                H264Ref *r = &sl->ref_list[side][side ? refn1 : refn0];
                // A decoded future picture can be a complete reference and
                // also carry DELAYED_PIC_REF while awaiting display order.
                if ((r->reference & ~DELAYED_PIC_REF) == PICT_FRAME &&
                    r->linesize[0] == sl->mb_linesize &&
                    r->linesize[1] == sl->mb_uvlinesize &&
                    r->linesize[2] == sl->mb_uvlinesize) {
                    raw = r;
                    swap = !side;
                }
            }
        }
#ifdef PAIR_STATS
        {
            unsigned w = qpix_put == h->h264qpel.put_h264_qpel_pixels_tab[0] ? 16 :
                         qpix_put == h->h264qpel.put_h264_qpel_pixels_tab[1] ? 8 : 4;
            unsigned kind = raw ? 1 + swap : 0;
            pair_count[kind]++;
            pair_area[kind] += w*w*(square ? 1 : 2);
        }
#endif
        mc_dir_part(h, sl, &sl->ref_list[swap][swap ? refn1 : refn0], n, square, height, delta, swap,
                    dest_y, dest_cb, dest_cr,
                    x_offset, y_offset, qpix_put, chroma_put,
                    pixel_shift, chroma_idc);
        if (raw) {
            ptrdiff_t offset = (mx >> 3) + (my >> 3) * sl->mb_uvlinesize;
            tmp_y  = raw->data[0] + (mx >> 2) + (my >> 2) * sl->mb_linesize;
            tmp_cb = raw->data[1] + offset;
            tmp_cr = raw->data[2] + offset;
        } else {
            mc_dir_part(h, sl, &sl->ref_list[1][refn1], n, square, height, delta, 1,
                        tmp_y, tmp_cb, tmp_cr,
                        x_offset, y_offset, qpix_put, chroma_put,
                        pixel_shift, chroma_idc);
        }
