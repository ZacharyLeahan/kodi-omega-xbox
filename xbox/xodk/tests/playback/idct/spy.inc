// SPDX-License-Identifier: LGPL-2.1-or-later
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static const uint8_t perm[64]={__PERM__};
static const uint8_t natural[64]={
 0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,
 32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63};
int active;
static unsigned long long counts[2][96];
static FILE *audit;
static void incr(int put,int16_t *block,uint8_t *dest,ptrdiff_t pitch){
    int mask=0,dcfast=1,cols=0,rows=0,nz=0,last=0;
    int16_t b[64];
    unsigned long long *p=counts[put];
    for(int i=0;i<64;i++){
        int j=perm[i];b[j]=block[i];
        if(!block[i])continue;
        nz++;
        last=i;
        mask|=1<<(j/16);
        if(j<16&&j!=0&&j!=2)dcfast=0;
        cols|=1<<(i&7);
        rows|=1<<(i>>3);
    }
    p[0]++;p[1]+=last==0;p[2]+=dcfast;p[3]+=cols<2;p[4]+=rows<2;
    p[5]+=nz==1;p[6]+=nz<4;p[7]+=nz;p[8]+=nz==0;p[9]+=cols<4;
    p[10]+=cols<16;p[11]+=rows<4;p[12]+=rows<16;
    p[16+(mask>>1)]++;
    p[24+mask]++;
    p[40+((mask>>1)|(dcfast<<3))]++;
    if((p[0]%127)==1){
        if(!audit)audit=fopen(getenv("CAPTURE"),"wb");
        if(!audit)abort();
        fwrite(&put,4,1,audit);fwrite(b,128,1,audit);
        for(int i=0;i<8;i++)fwrite(put?(uint8_t*)b:dest+i*pitch,8,1,audit);
    }
}
void report(void){if(audit)fclose(audit);
    for(int j=0;j<2;j++){
        printf("%s",j?"put":"add");
        for(int i=0;i<56;i++)printf(",%llu",counts[j][i]);
        puts("");
    }
}
static void spy_add(uint8_t *d,ptrdiff_t s,int16_t*b){if(active)incr(0,b,d,s);ff_simple_idct_add_int16_8bit(d,s,b);}
static void spy_put(uint8_t *d,ptrdiff_t s,int16_t*b){if(active)incr(1,b,d,s);ff_simple_idct_put_int16_8bit(d,s,b);}
