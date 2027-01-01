/* SPDX-License-Identifier: LGPL-2.1-or-later
 * Host-only line footprint model. All prefetches fill instantaneously.
 * Four-way LRU and 32-byte lines approximate the Xbox CPU's data L1.
 * This is neither a cycle simulator nor an estimate of bus traffic.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

enum Kind { READ, WRITE, OLD, SOON, OUTPUT };
typedef struct { uintptr_t key; unsigned source; } Entry;
static Entry cache[128][4];
static uint64_t requests[5], cold[5], used[5];

static void access_line(uintptr_t addr,unsigned kind)
{
    uintptr_t key=addr>>5;
    Entry *p=cache[key&127];
    int way=0;
    ++requests[kind];
    while(way<4 && p[way].key!=key)++way;
    unsigned tag;
    if(way==4){
        ++cold[kind];
        tag=kind;
        way=3;
    }else{
        tag=p[way].source;
        if(kind<=WRITE){
            if(tag>=OLD && kind==READ)++used[tag];
            tag=kind;
        }
    }
    for(int i=way;i;--i)p[i]=p[i-1];
    p[0]=(Entry){key,tag};
}

static void area(uintptr_t base,int pitch,int x,int y,int w,int h,unsigned kind)
{
    /* Clamp the visible footprint for edge emulation. Include the six-tap
     * luma support and bilinear chroma support when fractions are present. */
    const int width=pitch==1408?1280:640,height=pitch==1408?720:360;
    int left=x<0 ? 0 : x>=width ? width-1 : x;
    int right=x+w<1 ? 0 : x+w>width ? width-1 : x+w-1;
    int top=y<0 ? 0 : y>=height ? height-1 : y;
    int bottom=y+h<1 ? 0 : y+h>height ? height-1 : y+h-1;
    for(int r=top;r<=bottom;r++){
        uintptr_t row=base+r*pitch;
        access_line(row+left,kind);
        if (((row+right)>>5)!=((row+left)>>5))access_line(row+right,kind);
    }
}

void xb_audit(const uint8_t *p) { access_line((uintptr_t)p,SOON); }

void xb_prediction(const uint8_t *y,const uint8_t *u,const uint8_t *v,
                   int mx,int my,int square,int delta,int height)
{
    int width=square ? height : delta>=1408 ? height/2 : height*2;
    int fx=(mx&3)!=0,fy=(my&3)!=0;
    area((uintptr_t)y,1408,(mx>>2)-2*fx,(my>>2)-2*fy,width+5*fx,height+5*fy,READ);
    int w=width/2+((mx&7)!=0),h=height/2+((my&7)!=0);
    area((uintptr_t)u,704,mx>>3,my>>3,w,h,READ);
    area((uintptr_t)v,704,mx>>3,my>>3,w,h,READ);
}

void xb_old(const uint8_t *y,const uint8_t *u,const uint8_t *v,
            int mb_x,int sy,int sc,int dst)
{
    if(sy!=1408 || sc!=704)abort();
    int cy=(mb_x&1)*8,cc=(mb_x&3)*2;
    for(int i=0;i<8;i++)access_line((uintptr_t)y+32+sy*(cy+i),dst?OUTPUT:OLD);
    for(int i=0;i<2;i++){
        access_line((uintptr_t)u+32+sc*(cc+i),dst?OUTPUT:OLD);
        access_line((uintptr_t)v+32+sc*(cc+i),dst?OUTPUT:OLD);
    }
    /* Model destination pressure at macroblock entry. The real writes can
     * overlap prediction and also use intermediate weighted scratch buffers. */
    if(dst){
        area((uintptr_t)y,sy,0,0,16,16,WRITE);
        area((uintptr_t)u,sc,0,0,8,8,WRITE);
        area((uintptr_t)v,sc,0,0,8,8,WRITE);
    }
}

void xb_dump(void)
{
    for(int k=0;k<=OUTPUT;k++)
        printf("%llu,%llu,%llu,", (unsigned long long)requests[k],
               (unsigned long long)cold[k], (unsigned long long)used[k]);
    puts("");
}
