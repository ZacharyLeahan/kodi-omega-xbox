/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Private block replay. Store every 73rd coded inter block, bounded by
 * packet end. Require non-MPEG quantization and the same scan/qscale.
 */
    static FILE *f;
    static unsigned seen, kept;
    static int q;
    static uint8_t scan[64];
    int pos = ctx->h.gb.index;
    int r = mpeg4_decode_block_impl(ctx,block,n,1,0,0,0,prefix);
    if (r < 0 || ++seen % 73 || kept >= 4096) return r;
    const char *dir = getenv("DENSE_TAPE");
    if (!dir) return r;
    if (!f) {
        f = fopen(dir,"wb");
        if (!f || ctx->mpeg_quant) abort();
        q = ctx->h.c.qscale;
        memcpy(scan,ctx->h.c.intra_scantable.permutated,sizeof(scan));
        const RLTable *book = &ff_h263_rl_inter;
        fwrite(&q,4,1,f);
        fwrite(scan,1,64,f);
        fwrite(book->rl_vlc[q],4,554,f);
        for (int k=0;k<2;++k)fwrite(book->max_level[k],1,65,f);
        for (int k=0;k<2;++k)fwrite(book->max_run[k],1,65,f);
        fwrite(prefix,4,1296,f);
    }
    if (ctx->mpeg_quant || q!=ctx->h.c.qscale ||
        memcmp(scan,ctx->h.c.intra_scantable.permutated,64)) abort();
    int start=pos>>3;
    int bits=FFMIN(2048,ctx->h.gb.size_in_bits-start*8);
    int meta[5]={pos&7,ctx->h.gb.index-start*8,ctx->h.c.block_last_index[n],bits,n};
    if(bits<0 || meta[1]>bits) abort();
    uint8_t data[256]={0};
    memcpy(data,ctx->h.gb.buffer+start,(bits+7)>>3);
    fwrite(meta,4,5,f);
    fwrite(data,1,256,f);
    fwrite(block,2,64,f);
    ++kept;
    return r;
