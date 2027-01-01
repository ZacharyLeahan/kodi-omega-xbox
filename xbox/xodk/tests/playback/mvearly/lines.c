// SPDX-License-Identifier: LGPL-2.1-or-later
// Count exact 32-byte line sets touched by each *visible*, progressive,
// forward 16x16 reference. A lookback is deliberately a spatial distance,
// not a simulated CPU cache. This is for 1280-wide 4:2:0 film cases.
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <assert.h>
typedef long long count;
enum { MAX=3*65536 };
static int last[3][MAX], guessed[MAX];
typedef struct {
    count total,miss1,miss4,miss8,left,right,both,alternate,y,stock,yright,fresh,smart,allmb;
} Mode;
static Mode stat[3];
static count unique_hints,smart_hints,allmb_hints;
static int moving;
static count calls,ok,coded,zero,half,straddles,fragments,rows,stock,wide,large;
static int serial;
static inline void line(int fmt,int key,int p,int hints){
    assert(key>=0&&key<MAX);
    Mode *m=&stat[fmt];
    const int prev=last[fmt][key];
    if(serial==prev)return;
    last[fmt][key]=serial;
    m->total++;
    const int dist=serial-prev;
    if(dist>1)m->miss1++;
    if(dist>4)m->miss4++;
    if(dist>8){
        m->miss8++;
        if(!p)m->y++;
        if(fmt==0){
            if(guessed[key]&&serial-guessed[key]<=8)m->stock++;
            if(hints&1)m->left++;
            if(hints&2){m->right++;if(!p)m->yright++;}
            if(hints&3)m->both++;
            if(hints&4)m->alternate++;
            if(hints&8)m->fresh++;
            if(hints&16)m->allmb++;
            if((hints&8)||(moving&&(hints&2)))m->smart++;
        }
    }
}
static inline void probe(int p,int w,int h,int x,int y) {
    if((unsigned)x>=w||(unsigned)y>=h)return;
    int k=(p<<16)+y*(w>>5)+(x>>5);
    guessed[k]=serial;stock++;
}
static void count_plane(int p,int w,int h,int x,int y,int bw,int bh,int mask){
    int xend=x+bw-1,yend=y+bh-1;
    int x0=x>>5,x1=xend>>5;
    if(x1!=x0)straddles++;
    int lo=x>>3,hi=xend>>3;
    fragments+=bh*(hi-lo+1);rows+=bh;
    for(int j=y;j<=yend;j++){
        const int k=(p<<16)+j*(w>>5);
        int hints=mask&&(j-y<(p?8:16));
        int odd=!((j-y)&1);
        int cheap=(xend&31)<(p?8:16);
        unique_hints+=hints&&cheap;
        smart_hints+=hints&&(moving||cheap);
        const int any=(j-y<(p?8:16))&&(moving||cheap);
        allmb_hints+=any;
        int endmask=(any?16:0)|(hints?(2|(odd?4:0)|(cheap?8:0)):0);
        line(0,k+x0,p,(hints?1:0)|(x0==x1?endmask:0));
        if(x1!=x0)line(0,k+x1,p,endmask);
    }
    for(int j=(y>>3);j<=(yend>>3);j++){
        int first=j==(y>>3)?(y&7):0;
        int end=j==(yend>>3)?(yend&7):7;
        int base=(p<<16)+j*(w>>2);
        for(int k=base+2*lo;k<=base+2*hi;k+=2){
            line(1,k+(first&1),p,0);
            if(first!=end)line(1,k+1-(first&1),p,0);
            line(2,k+(first>>2),p,0);
            if((first>>2)!=(end>>2))line(2,k+(end>>2),p,0);
        }
    }
}
static void analyze(const char *name,const char *path){
    FILE *in=fopen(path,"rb");if(!in)abort();
    int dims[4];
    if(fread(dims,sizeof dims,1,in)!=1)abort();
    int w=dims[0],h=dims[1];
    assert(w==1280&&h>32&&h<=720&&!(h&1));
    int16_t row[6];int prev=-1;int mbw=w>>4;
    while(fread(row,sizeof row,1,in)==1){
        int f=row[0],bx=row[1],by=row[2],dx=row[3],dy=row[4],cbp=row[5]&63;
        int x=bx*16+(dx>>1),y=by*16+(dy>>1);
        int bw=16+(dx&1),bh=16+(dy&1);
        int cw=8+!!(dx&3),ch=8+!!(dy&3);
        serial=f*65536+by*mbw+bx;
        assert(serial>prev);
        prev=serial;
        calls++;
        if(x<0||y<0||x+bw>w||y+bh>h||(x>>1)+cw>w/2||(y>>1)+ch>h/2)continue;
        ok++;
        if(!dx&&!dy)zero++;
        if(dx||dy)if((dx&1)||(dy&1))half++;
        if(abs(dx)+abs(dy)>=32)large++;
        if(cbp)coded++;
        moving=abs(dx)>=16||abs(dy)>=16;
        if(((x&7)+bw)>16||((y&7)+bh)>16)wide++;
        count_plane(0,w,h,x,y,bw,bh,cbp);
        for(int p=1;p<=2;p++)count_plane(p,w/2,h/2,x>>1,y>>1,cw,ch,cbp);
        for(int k=0;k<4;k++)probe(0,w,h,x+72,y+4*(bx&3)+k);
        for(int p=1;p<=2;p++)probe(p,w/2,h/2,(x>>1)+68,(y>>1)+(bx&7));
    }
    if(!feof(in)||ferror(in)||fclose(in)||!ok)abort();
    printf("%s,%d,%d,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld",name,w,h,calls,ok,coded,zero,half,large,wide,straddles,fragments,rows,stock);
    for(int i=0;i<3;i++){
        Mode m=stat[i];
        printf(",%lld,%lld,%lld,%lld",m.total,m.miss1,m.miss4,m.miss8);
    }
    Mode m=stat[0];
    printf(",%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld,%lld\n",m.left,m.right,m.both,m.alternate,m.y,m.yright,m.stock,m.fresh,unique_hints,m.smart,smart_hints,m.allmb,allmb_hints);
}
int main(int argc,char **argv){
    if(argc!=3)return 1;
    analyze(argv[1],argv[2]);
    return 0;
}
