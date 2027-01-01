// SPDX-License-Identifier: LGPL-2.1-or-later
#include "packed.h"
static unsigned tab[128*4+8] __attribute__((aligned(16)));
static unsigned data[32] __attribute__((aligned(16)));
static unsigned char src[40] __attribute__((aligned(16)));
static unsigned char out[8];
int mainCRTStartup(void) {
 for(unsigned n=0;n<65536;n++){
  for(unsigned j=0;j<40;j++)src[j]=(n*37+j*7) >> 2;
  src[0]=n;src[2]=n>>8;src[16]=~n;src[18]=~(n>>8);
  for(int j=0;j<8;j++)out[j]=51;
  p3_refs(out+2,src);
  if(out[2]!=src[0]||out[3]!=src[2]||out[4]!=src[16]||out[5]!=src[18])return 2;
  if(out[0]!=51||out[1]!=51||out[6]!=51||out[7]!=51)return 3;
 }
 for(int p=4;p<=128;p+=4){
  for(int j=0;j<32;j++)data[j]=j^0x4422ff55u;
  for(unsigned j=0;j<520;j++)tab[j]=0xfedcba98u;
  p3_write_rows(tab+4,data,p);
  for(int j=-4;j<516;j++){
   unsigned expected=j>=0 && j/p<4 && j%p<4 ? data[j/p*8+j%p] : 0xfedcba98u;
   if(tab[j+4]!=expected)return 5;
  }
 }
 return 0;
}
