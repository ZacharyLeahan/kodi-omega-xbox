if(!emu && !pixel_shift && chroma_idc==1 && !sl->is_complex &&
       !h->avctx->active_thread_type && luma_xy && !MB_FIELD(sl)){
        for(int z=0;z<2;++z){
            int avg=qpix_op==h->h264qpel.avg_h264_qpel_pixels_tab[z];
            if(avg || qpix_op==h->h264qpel.put_h264_qpel_pixels_tab[z]){
                const int w=16>>z;
                p3_request(pic->data[0],full_mx,full_my,w,luma_xy,avg);
                if(!square)p3_request(pic->data[0],full_mx+delta%sl->mb_linesize,
                                      full_my+delta/sl->mb_linesize,w,luma_xy,avg);
                break;
            }
        }
    }
