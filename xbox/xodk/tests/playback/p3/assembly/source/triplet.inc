// SPDX-License-Identifier: LGPL-2.1-or-later
// Guard the full integer, one-reference 4:2:0 subcase at the partition boundary.
// Keep FFmpeg's order for prefetch, residuals, deblocking and reference retirement.
#if SIMPLE && BITS==8 && CHROMA_IDC==1
        const int use0=!!IS_DIR(mb_type,0,0);
        const int use1=!!IS_DIR(mb_type,0,1);
        int done=0;
        if (use0!=use1 && sl->pwt.use_weight!=1 && !MB_FIELD(sl) &&
            !(((uintptr_t)dest_y | (uintptr_t)sl->mb_linesize)&15)) {
            const int ref=sl->ref_cache[use1][scan8[0]];
            const int mx=sl->mv_cache[use1][scan8[0]][0]+sl->mb_x*64;
            const int my=sl->mv_cache[use1][scan8[0]][1]+sl->mb_y*64;
            if (!((mx|my)&7) && mx>=0 && my>=0 && ref>=0 && ref<sl->ref_count[use1] &&
                mx<=(h->mb_width-1)*64 && my<=(h->mb_height-1)*64) {
                const H264Ref *pic=&sl->ref_list[use1][ref];
                const int yp=sl->mb_linesize;
                const int cp=sl->mb_uvlinesize;
                const int yoff=(mx>>2)+(my>>2)*yp;
                const int coff=(mx>>3)+(my>>3)*cp;
#ifdef COUNT_TILE
                ++p3_hits;
#endif
                p3_tile(dest_y,dest_cb,dest_cr,pic->data[0]+yoff,
                        pic->data[1]+coff,pic->data[2]+coff,yp,cp);
                done=1;
            }
        }
        if (!done)
#endif
