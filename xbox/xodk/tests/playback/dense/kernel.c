// SPDX-License-Identifier: LGPL-2.1-or-later
// Validate the complete i686 reservoir including scan guards, sign, invalid
// runs, end markers, all bit alignments and final unconsumed suffix.
typedef unsigned char uint8_t;
typedef unsigned uint32_t;
typedef short int16_t;
typedef unsigned short uint16_t;
typedef struct XboxVLC { uint8_t bits, run; int16_t level; } XboxVLC;
#include "reservoir.inc"

static unsigned rng = 0xfaded817u;
static uint32_t next(void) {
    rng = rng*1664525u+1013904223u;
    return rng;
}
static XboxVLC table[1296];
static uint8_t input[168], scan[64], saved[168];
static int16_t actual[66], expected[66];

static unsigned first(unsigned bit, int n) {
    unsigned key=0;
    for(int j=0; j<n; ++j) {
        unsigned k=bit+j;
        key=(key<<1)|((input[k>>3]>>(7-(k&7)))&1);
    }
    return key;
}

int verify(void) {
    for(int i=0;i<64;++i)scan[i]=(19*i)&63;
    for(int mode=0;mode<5;++mode) {
        for(int i=0;i<1296;++i) {
            XboxVLC *v=table+i;
            v->bits = i<1024 ? 3+next()%8 : 11+next()%3;
            v->level = (int16_t)next();
            unsigned r=next()>>4;
            v->run=mode==0?1:1+r%20+(r%15==0?192:0);
            if ((mode!=0 && i<34) || (mode>1 && r%7==0)) {
                v->bits=0; v->run=64; v->level=0;
            }
        }
        for (unsigned k=0; k<1024*8*64; ++k) {
            unsigned pos=8*(next()%12) + ((k>>10)&7);
            int index=(int)(k>>13)-1;
            for(int i=0;i<168;i+=4) {
                unsigned v=next();
                input[i]=v; input[i+1]=v>>8; input[i+2]=v>>16; input[i+3]=v>>24;
            }
            unsigned bits=((k&1023)<<3)|((k>>13)&7);
            unsigned value=bits<<(19-(pos&7)), start=pos>>3;
            input[start]=value>>24; input[start+1]=value>>16; input[start+2]=value>>8;
            if(mode==4 && !(k&15))
                for(int i=start+3;i<168;++i)input[i]=0;
            for(int i=0;i<168;++i)saved[i]=input[i];
            for(int i=0;i<66;++i)actual[i]=expected[i]=(int16_t)0x836d;
            unsigned limit=mode<3?168*8-32:pos+((k>>8)%61)-1;
            if(limit>168*8-32)limit=0;
            DenseState state={pos,index};
            unsigned token=dense_run(input,&state,actual+1,scan+62,table,limit);
            int fp;
            __asm__ volatile("fld1; fld1; faddp; fistpl %0":"=m"(fp)::"memory");
            if(fp!=2)return 11+mode*10;
            // Walk at exact bit granularity. The optimized reader may stop
            // at a refill boundary near EOF. It cannot skip a token.
            unsigned expected_token=0;
            while(pos<state.bit) {
                if(pos+10>limit+32)return 12+mode*10;
                unsigned key=first(pos,10);
                XboxVLC v=table[key];
#if DENSE_LONG
                if(!v.bits && key<34) v=table[1024+first(pos,13)];
#endif
                if(!v.bits)return 13+mode*10;
                pos+=v.bits;
                index+=v.run;
                if(index>62) {
                    expected_token=(uint32_t)(uint16_t)v.level<<16 | (unsigned)v.run<<8 | v.bits;
                    break;
                }
                expected[1+scan[index]]=v.level;
            }
            if(token!=expected_token || pos!=state.bit || index!=state.index)return 14+mode*10;
            if(!token && pos<=limit) {
                unsigned key=first(pos,10);
                XboxVLC v=table[key];
#if DENSE_LONG
                if(!v.bits && key<34) v=table[1024+first(pos,13)];
#endif
                if(v.bits)return 15+mode*10;
            }
            for(int i=0;i<66;++i)if(actual[i]!=expected[i])return 16+mode*10;
            for(int i=0;i<168;++i)if(saved[i]!=input[i])return 17+mode*10;
        }
    }
    return 19;
}
