// SPDX-License-Identifier: LGPL-2.1-or-later
// Execute the original COFF macroblock-reader routines on retained, coded
// inter blocks. Standalone Win32 with no operating-system calls.
#include "libavcodec/mpeg4videodec.h"
#include "libavcodec/rl.h"
#include "libavcodec/h263data.h"
#include "arms.h"

typedef struct Record {
    int start, stop, last, bits, n;
    uint8_t buffer[256];
    int16_t block[64];
} Record;
typedef struct Tape {
    int q;
    uint8_t scan[64];
    RL_VLC_ELEM vlc[554];
    int8_t max_level[2][65], max_run[2][65];
    uint32_t prefix[1296];
    Record entries[4096];
} Tape;
_Static_assert(sizeof(Record)==404, "unexpected record layout");
_Static_assert(sizeof(Tape)==1662512, "unexpected table layout");
extern const Tape tape;
extern const uint32_t nrec;
typedef struct Book {
    RL_VLC_ELEM raw[554];
    uint32_t prefix[1552];
} Book;
_Static_assert(sizeof(Book)==8424, "unexpected book layout");
extern const Book books[32];
uint32_t dense_rows[32][1552];
extern void core_densepair_init(void);
static Mpeg4DecContext ctx;
static AVCodecContext decoder;
RLTable ff_h263_rl_inter;
static unsigned logged;
static uint32_t original[1024];
static const uint32_t *tables[N_ARMS];
static int16_t scratch[72] __attribute__((aligned(32)));
void report_error(void);
void report_error(void) { ++logged; }
static void select_row(int q) {
    ctx.mpeg_quant=(q==0);
    ctx.h.c.qscale=q?q:3;
    for (int i=0;i<1024;++i)original[i]=(books[q].prefix[i]&255)?books[q].prefix[i]:0;
    for (int arm=0;arm<N_ARMS;++arm)tables[arm]=dense[arm]?dense_rows[q]:original;
}
static int setup(void) {
    ctx.h.c.avctx=&decoder;
    if(tape.q<1 || tape.q>31)return 1;
    for(int i=0;i<64;++i)ctx.h.c.intra_scantable.permutated[i]=tape.scan[i];
    for(int i=0;i<2;++i) {
        ff_h263_rl_inter.max_level[i]=(int8_t*)tape.max_level[i];
        ff_h263_rl_inter.max_run[i]=(int8_t*)tape.max_run[i];
    }
    for(int q=0;q<32;++q)ff_h263_rl_inter.rl_vlc[q]=(RL_VLC_ELEM*)books[q].raw;
    core_densepair_init();
    for(int q=0;q<32;++q)for(int i=0;i<1552;++i)
        if(dense_rows[q][i]!=books[q].prefix[i])return 2;
    for (int i=0;i<1296;++i)if(tape.prefix[i]!=dense_rows[tape.q][i])return 3;
    select_row(tape.q);
    return 0;
}
static void load(const Record *rec) {
    ctx.h.gb.buffer=rec->buffer;
    ctx.h.gb.index=rec->start;
    ctx.h.gb.size_in_bits=rec->bits;
    ctx.h.gb.size_in_bits_plus8=rec->bits+8;
}

// Encode deterministic, ordinary signed symbols. Include exactly the last
// legal scan position, the first illegal crossing, and near-end dispatch.
static Record fixture;
static int16_t control[72];
static unsigned put(unsigned pos,unsigned bits,unsigned n) {
    for(unsigned i=0;i<n;++i) {
        unsigned at=pos+i, bit=(bits>>(n-1-i))&1;
        fixture.buffer[at>>3] |= (uint8_t)(bit<<(7-(at&7)));
    }
    return pos+n;
}
static int same(int valid) {
    int base=0, index=0, last=0;
    unsigned logs=0;
    for(int arm=0;arm<N_ARMS;++arm) {
        load(&fixture);
        for(int i=0;i<72;++i)scratch[i]=(int16_t)(i+17);
        ctx.h.c.block_last_index[0]=-1;
        logged=0;
        int ret=arms[arm](&ctx,scratch,0,tables[arm]);
        if(!arm) {
            base=ret; index=ctx.h.gb.index; last=ctx.h.c.block_last_index[0]; logs=logged;
            if((valid && (ret || logged || index!=fixture.stop)) || (!valid && !ret))return 600001;
            for(int i=0;i<72;++i)control[i]=scratch[i];
        } else {
            if(ret!=base || index!=ctx.h.gb.index || last!=ctx.h.c.block_last_index[0] || logs!=logged)return 600100+arm;
            for(int i=0;i<72;++i)if(control[i]!=scratch[i])return 600200+arm;
        }
    }
    return 0;
}
static int boundaries(int q) {
    const uint32_t *prefixes=books[q].prefix;
    for(unsigned prefix=0;prefix<8192;++prefix) {
        uint32_t token=prefixes[prefix>>3];
        if(!(token&255) && prefix<272)token=prefixes[1024+prefix];
        unsigned bits=token&255, run=(token>>8)&255;
        if(!bits)continue;
        for(int esc=0;esc<3;++esc) for(unsigned align=0;align<8;++align)
            for(int lead=0;lead<2;++lead) {
                for(int i=0;i<16;++i)fixture.buffer[i]=0;
                unsigned pos=fixture.start=align;
                if(lead)pos=put(pos,4,3);
                if(esc==1)pos=put(pos,6,8);
                if(esc==2)pos=put(pos,14,9);
                pos=put(pos,prefix>>(13-bits),bits);
                if(run<192)pos=put(pos,14,5);
                fixture.stop=pos;
                fixture.bits=pos+32;
                int legal=1;
                if(esc==2) {
                    int level=(int16_t)(token>>16);
                    if(level<0)level=-level;
                    int extra=tape.max_run[run>>7][level/(q?2*q:1)]+1;
                    legal=lead+((run-1)&63)+extra+(run<192)<64;
                }
                int err=same(legal);
                if(err)return err;
            }
    }
    const unsigned tails[]={0,1,15,31,32,64};
    // Third escape. Exercise both marker errors, extreme signed levels and
    // the transition from direct symbols into the ordinary reader.
    for(unsigned marker=0;marker<4;++marker) for(unsigned lead=0;lead<2;++lead)
        for(unsigned align=0;align<8;++align) for(unsigned run=0;run<64;++run)
        for(int sign=0;sign<2;++sign) {
            for(int i=0;i<16;++i)fixture.buffer[i]=0;
            unsigned pos=fixture.start=align;
            if(lead)pos=put(pos,4,3);
            pos=put(pos,15,9);
            pos=put(pos,1,1);
            pos=put(pos,run,6);
            pos=put(pos,marker>>1,1);
            pos=put(pos,sign?2048:2047,12);
            pos=put(pos,marker&1,1);
            fixture.stop=pos;
            fixture.bits=pos+32;
            int err=same(marker==3 && lead+run<64);
            if(err)return err+20000;
        }
    for(unsigned n=0;n<=64;++n) for(unsigned align=0;align<8;++align)
        for(unsigned tail=0;tail<6;++tail) {
            for(int i=0;i<64;++i)fixture.buffer[i]=0;
            unsigned pos=fixture.start=align;
            for(unsigned i=0;i<n;++i)pos=put(pos,4+(i&1),3);
            pos=put(pos,15,5);
            fixture.stop=pos;
            fixture.bits=pos+tails[tail];
            int err=same(n<64);
            if(err)return err+10000;
        }
    return 0;
}
int exercise(void);
int exercise(void) {
    int err=setup();
    if(err)return err;
    for(int q=0;q<32;++q) {
        select_row(q);
        err=boundaries(q);
        if(err)return 1000000*q+err;
    }
    return 19;
}
// The assembly bridges isolate the internal two-register ABI from this test.
int verify(void);
int verify(void) {
    int err=setup();
    if(err)return err;
    for(unsigned i=0;i<nrec;++i) {
        const Record *rec=tape.entries+i;
        if(rec->n<0 || rec->n>=6 || rec->start<0 || rec->stop>rec->bits || rec->bits>2048)return 50;
        for(int arm=0;arm<N_ARMS;++arm) {
            load(rec);
            for(int k=0;k<72;++k)scratch[k]=k<64 ? 0 : -73;
            ctx.h.c.block_last_index[rec->n]=-1;
            int rc=arms[arm](&ctx,scratch,rec->n,tables[arm]);
            if(rc || logged)return 100000+arm*10000+i;
            if(ctx.h.gb.index!=rec->stop)return 200000+arm*10000+i;
            if(ctx.h.c.block_last_index[rec->n]!=rec->last)return 300000+arm*10000+i;
            for(int k=0;k<64;++k)
                if(rec->block[k]!=scratch[k])return 400000+arm*10000+i;
            for(int k=64;k<72;++k)if(scratch[k]!=-73)return 500000+arm*10000+i;
        }
    }
    return 19;
}
static unsigned stamp(void) {
    unsigned lo,hi;
    __asm__ volatile("rdtsc" : "=a"(lo),"=d"(hi) :: "memory");
    return lo;
}
static __attribute__((noinline)) unsigned timed(int arm) {
    if(setup())return 0;
    unsigned start=0;
    for(int j=0;j<33;++j) {
        if(j==1)start=stamp();
        for(unsigned k=0;k<nrec;++k) {
            const Record *rec=tape.entries+k;
            load(rec);
            arms[arm](&ctx,scratch,rec->n,tables[arm]);
        }
    }
    return stamp()-start;
}
#include "entry.h"
