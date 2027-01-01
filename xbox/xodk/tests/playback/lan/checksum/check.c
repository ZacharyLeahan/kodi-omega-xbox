// SPDX-License-Identifier: BSD-3-Clause
// Link the exact replacement COFF object and symbol-renamed SDK member into
// the same native i686 test. No host network or raw sockets. Synthetic bytes.
#include "lwip/inet_chksum.h"
#include "lwip/def.h"
#include <stdint.h>
#include <stddef.h>
#define REF(name) extern __typeof__(name) stock_##name
REF(inet_chksum);
REF(inet_chksum_pbuf);
REF(inet_chksum_pseudo);
REF(inet_chksum_pseudo_partial);
REF(ip6_chksum_pseudo);
REF(ip6_chksum_pseudo_partial);
REF(ip_chksum_pseudo);
REF(ip_chksum_pseudo_partial);

extern void* __stdcall host_alloc(void*, unsigned, unsigned, unsigned) __asm__("_VirtualAlloc@16");
extern int __stdcall host_protect(void*, unsigned, unsigned, unsigned*) __asm__("_VirtualProtect@16");
extern void* __stdcall host_get(unsigned) __asm__("_GetStdHandle@4");
extern int __stdcall host_write(void*, const void*, unsigned, unsigned*, void*) __asm__("_WriteFile@20");
u16_t lwip_htons(u16_t x) { return (u16_t)((x>>8) | (x<<8)); }
static unsigned rng=214321;
static unsigned next(void) {
    unsigned x=rng;
    x ^= x<<13; x ^= x>>17; x ^= x<<5;
    return rng=x;
}
static unsigned int cases[5];
static unsigned int clocks[13][2];
static struct pbuf buffers[4];
static ip_addr_t src4,dst4,src6,dst6;
static volatile unsigned accumulated;

static int contiguous(const unsigned char* p,unsigned len) {
    // Independent byte order oracle, including the two zero representations.
    unsigned sum=0;
    for (unsigned i=0;i<len;++i)
        sum+=(unsigned)p[i]<<((i&1)*8);
    while (sum>65535) sum=(sum>>16)+(sum&65535);
    unsigned v=inet_chksum(p,len);
    if (v!=stock_inet_chksum(p,len) || v!=65535-sum) return 1;
    ++cases[0];
    return 0;
}

#define MATCH(n,...) do { if(n(__VA_ARGS__) != stock_##n(__VA_ARGS__)) return 1; }while(0)
static int chain(unsigned char* base,unsigned size,unsigned off,unsigned partial) {
    unsigned remain=size;
    struct pbuf* b=buffers;
    for (unsigned i=0;i<4;++i) {
        unsigned n=i==3 ? remain : (next()%(remain+1));
        b[i].next=i==3?NULL:&b[i+1];
        b[i].tot_len=remain;
        b[i].len=n;
        b[i].payload=base+off;
        off+=n;
        remain-=n;
    }
    MATCH(inet_chksum_pbuf,b);
    MATCH(inet_chksum_pseudo,b,6,size,ip_2_ip4(&src4),ip_2_ip4(&dst4));
    MATCH(inet_chksum_pseudo_partial,b,17,size,partial,ip_2_ip4(&src4),ip_2_ip4(&dst4));
    MATCH(ip6_chksum_pseudo,b,6,size,ip_2_ip6(&src6),ip_2_ip6(&dst6));
    MATCH(ip6_chksum_pseudo_partial,b,17,size,partial,ip_2_ip6(&src6),ip_2_ip6(&dst6));
    MATCH(ip_chksum_pseudo,b,6,size,&src4,&dst4);
    MATCH(ip_chksum_pseudo,b,6,size,&src6,&dst6);
    MATCH(ip_chksum_pseudo_partial,b,17,size,partial,&src4,&dst4);
    MATCH(ip_chksum_pseudo_partial,b,17,size,partial,&src6,&dst6);
    ++cases[2];
    return 0;
}
static int validate(unsigned char* p,unsigned n){
    struct pbuf* b=buffers;
    b->next=NULL;b->tot_len=b->len=n;b->payload=p;
    p[16]=p[17]=0;
    u16_t sum=stock_ip_chksum_pseudo(b,6,n,&src4,&dst4);
    p[16]=sum;p[17]=sum>>8;
    if (ip_chksum_pseudo(b,6,n,&src4,&dst4)!=0) return 1;
    unsigned idx=next()%n, mask=1u<<(next()%8);
    p[idx]^=mask;
    if (!ip_chksum_pseudo(b,6,n,&src4,&dst4)) return 2;
    MATCH(ip_chksum_pseudo,b,6,n,&src4,&dst4);
    ++cases[3];
    return 0;
}
typedef __typeof__(ip_chksum_pseudo) pseudo_fn;
static __attribute__((noinline)) unsigned elapsed(unsigned char* base, pseudo_fn* fn) {
    unsigned sum=0;
    struct pbuf* b=buffers;
    b->next=NULL;
    b->len=b->tot_len=1480;
    unsigned start=__builtin_ia32_rdtsc();
    for(unsigned i=0;i<1024;++i) {
        b->payload=base+34+2048u*(i&31);
        sum+=fn(b,6,1480,&src4,&dst4);
    }
    accumulated+=sum;
    return (unsigned)__builtin_ia32_rdtsc()-start;
}
int checkloop(void) {
    if (sizeof(void*)!=4 || offsetof(struct pbuf,len)!=10 || offsetof(ip_addr_t,type)!=20) return 26;
    unsigned char* raw=host_alloc(NULL,73728,0x2000,1);
    if (!raw) return 27;
    unsigned char* base=host_alloc(raw+4096,65536,0x1000,4);
    if (!base || base!=raw+4096) return 28;
    src4.type=dst4.type=IPADDR_TYPE_V4;src6.type=dst6.type=IPADDR_TYPE_V6;
    ip_2_ip4(&src4)->addr=next();ip_2_ip4(&dst4)->addr=next();
    for(unsigned i=0;i<4;++i) {
        ip_2_ip6(&src6)->addr[i]=next();ip_2_ip6(&dst6)->addr[i]=next();
    }
    for (unsigned i=0;i<65536;++i) base[i]=(unsigned char)next();
    for(unsigned n=20;n<=1520;++n)
        if(validate(base+(n&31),n))return 29;
    unsigned old;
    for(unsigned mode=0;mode<5;++mode) {
        if(mode && !host_protect(base,65536,4,&old)) return 30;
        for(unsigned i=0;i<65536;++i)
            base[i]=mode==0?0:mode==1?255:mode==2?(i%4?255:0):mode==3?(i&1?0x55:0xAA):next();
        // No stores allowed. First and last pages outside the test range have
        // no access. Changing length sweeps alignment at the trailing edge.
        if(!host_protect(base,65536,2,&old)) return 31;
        for(unsigned n=0;n<=2048;++n){
            if(contiguous(base,n)||contiguous(base+65536-n,n)) return 32;
            cases[1]+=2;
        }
        for(unsigned n=65500;n<=65535;++n){
            if(contiguous(base,n)||contiguous(base+65536-n,n)) return 33;
            cases[1]+=2;
        }
        if(mode==4){
            for(unsigned align=0;align<32;++align)
                for(unsigned n=0;n<=1536;++n)
                    if(contiguous(base+align,n)) return 34;
            for(unsigned i=0;i<2048;++i) {
                unsigned n=next()&4095,off=next()&31,part=next()%(n+1);
                if(chain(base,n,off,part))return 35;
            }
            if(chain(base,65535,1,65535))return 36;
        }
        for(unsigned n=127;n<165;n++) {
            if(chain(base,n,65536-n,n-1))return 37;
        }
    }
    for(unsigned r=0;r<13;r++) {
        for(unsigned j=0;j<2;j++) {
            unsigned variant=j^(r&1);
            clocks[r][variant]=elapsed(base,variant?ip_chksum_pseudo:stock_ip_chksum_pseudo);
        }
    }
    unsigned wrote=0;
    cases[4]=accumulated;
    if(!host_write(host_get(0xfffffff5u),cases,sizeof(cases),&wrote,NULL)||wrote!=sizeof(cases))return 38;
    if(!host_write(host_get(0xfffffff5u),clocks,sizeof(clocks),&wrote,NULL)||wrote!=sizeof(clocks))return 39;
    return 19;
}
