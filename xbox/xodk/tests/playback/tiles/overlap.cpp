// SPDX-License-Identifier: GPL-2.0-or-later
// Offline analysis of p3/assembly/source/requests.h v1. No player integration.
// See README.md for the assumptions, geometry and exclusions.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
namespace fs=std::filesystem;
using u64=uint64_t;
using u32=uint32_t;
constexpr int W=1280,H=720,N=115;
static void check(bool ok,const char *why){if(!ok)throw runtime_error(why);}

struct Req {
    int x,y,n,p,ref,now,avg;
    int a()const{return p&3;}
    int b()const{return p>>2;}
    bool diag()const{return (a()==2&&b())||(b()==2&&a());}
};
struct Rect {int plane,x,y,w,h; bool quarter;};
enum Axis {V,HOR};
static vector<Req> read(const fs::path &path) {
    ifstream in(path,ios::binary);
    u32 header[4]{};
    check(bool(in.read((char*)header,sizeof header)),"Missing header");
    check(header[0]<=400000&&!header[1]&&header[2]==N&&header[3]==1,"Wrong recording");
    vector<Req> v;
    int prev=0;
    for(u32 j=0;j<header[0];j++){
        u32 record[2]{};
        check(bool(in.read((char*)record,sizeof record)),"Short trace");
        u32 k=record[0],epoch=record[1];
        Req r{int(k&2047),int((k>>11)&1023),8<<((k>>25)&1),int((k>>21)&15),
              int(epoch&65535),int(epoch>>16),int((k>>26)&1)};
        check(!(k>>27)&&r.p&&r.ref>0&&r.ref<r.now&&r.now<=N&&r.now>=prev,"Bad key");
        check(r.x>=2*!!r.a()&&r.x+r.n+3*!!r.a()<=W&&
              r.y>=2*!!r.b()&&r.y+r.n+3*!!r.b()<=H,"Bad support");
        v.push_back(r);prev=r.now;
    }
    check(in.peek()==EOF,"Trailing bytes");
    return v;
}

// Each row is one interval, including the union of two arms at odd/odd positions.
template<class F> void raw(const Req &r,F fn) {
    const int y0=r.y-2*!!r.b(),y1=r.y+r.n+3*!!r.b();
    const int shift=r.b()==3;
    for(int y=y0;y<y1;y++){
        if(!r.a())fn(r.x,y,r.n);
        else if(!r.b()||r.diag()||(y>=r.y+shift&&y<r.y+shift+r.n))
            fn(r.x-2,y,r.n+5);
        else fn(r.x+(r.a()==3),y,r.n);
    }
}

// Source-only, fully associative line model. Keep one exact LRU stack per
// capacity, independent of the eight- and 32-request footprint comparisons.
struct LRU {
    struct Link {int prev,next,key; bool dirty;};
    vector<Link> list;
    vector<int> pos;
    int slots,first=-1,last=-1,used=0;
    u64 misses=0,allocate=0,dirty=0;
    LRU(int n,int keys):list(n),pos(keys,-1),slots(n){}
    void touch(int key,bool write=false) {
        int i=pos[key];
        if(i<0) {
            ++misses;
            allocate+=write;
            dirty+=write;
            if(used<slots)i=used++;
            else {
                i=last;
                last=list[i].prev;
                list[last].next=-1;
                pos[list[i].key]=-1;
            }
            pos[key]=i;
        } else {
            if(write&&!list[i].dirty){++dirty;list[i].dirty=true;}
            write=list[i].dirty;
            if(i==first)return;
            auto link=list[i];
            list[link.prev].next=link.next;
            if(link.next>=0)list[link.next].prev=link.prev;
            else last=link.prev;
        }
        list[i]={-1,first,key,write};
        if(first>=0)list[first].prev=i;
        else last=i;
        first=i;
    }
};

// Compare optional full-row reuse against raw source lines. Charge write
// allocation and dirty eviction once per residency, including a final drain.
// Each reference has disjoint keys for its source, two possible derived
// planes and two one-bit validity planes.
struct Bus {
    static constexpr int raw_lines=1408*H/32, plane_lines=2*W*H/32,
        mask_lines=W*H/256, stride=raw_lines+2*plane_lines+2*mask_lines;
    LRU cache{4096,(N+1)*stride};
    bool active[N+1]{};
    int base=0;
    u64 raw_load=0,derived_load=0,mask_load=0;
    void begin(int ref,int planes){
        base=ref*stride;
        if(active[ref])return;
        active[ref]=true;
        for(int k=0;k<planes*mask_lines;k++)
            cache.touch(base+raw_lines+2*plane_lines+k,true);
    }
    void flags(int axis,int x,int y,int width,bool write){
        u64 start=cache.misses;
        for(int k=x/256;k<=(x+width-1)/256;k++)
            cache.touch(base+raw_lines+2*plane_lines+axis*mask_lines+y*(W/256)+k,write);
        if(!write)mask_load+=cache.misses-start;
    }
    void input(int x,int y,int w,int h){
        check(x>=0&&y>=0&&x+w<=W&&y+h<=H,"Source rectangle");
        u64 start=cache.misses;
        for(int j=y;j<y+h;j++)for(int k=x/32;k<=(x+w-1)/32;k++)
            cache.touch(base+j*44+k);
        raw_load+=cache.misses-start;
    }
    void output(Rect r,int bpp,int j,int n,bool write){
        u64 start=cache.misses;
        for(int y=r.y+j;y<r.y+j+n;y++)
            for(int k=r.x*bpp/32;k<=((r.x+r.w)*bpp-1)/32;k++)
                cache.touch(base+raw_lines+r.plane*plane_lines+y*(W*bpp/32)+k,write);
        if(!write)derived_load+=cache.misses-start;
    }
    void finish(Req req,Rect r,int bpp,bool vert,unsigned bits,unsigned admit=~0u) {
        for(int j=0;j<r.h;){
            bool hit=!!(bits&(1u<<j));
            int k=j+1;
            while(k<r.h&&bool(bits&(1u<<k))==hit)++k;
            int n=k-j;
            if(hit){
                if(r.quarter)input(r.x+(req.a()==3),r.y+j+(req.b()==3),r.w,n);
            } else if(vert)input(r.x,r.y+j-2,r.w,n+5);
            else input(r.x-2,r.y+j,r.w+5,n);
            if(hit||admit==~0u)output(r,bpp,j,n,!hit);
            else for(int i=j;i<k;i++)if(admit&(1u<<i))output(r,bpp,i,1,true);
            j=k;
        }
    }
    void report(ostream&out,const string&tag,const char *policy){
        check(cache.misses==raw_load+derived_load+mask_load+cache.allocate,"Line ledger");
        out<<tag<<','<<policy<<','<<raw_load<<','<<derived_load<<','<<mask_load<<','
           <<cache.allocate<<','<<cache.dirty<<','<<(cache.misses+cache.dirty)*32<<','
           <<(cache.misses+cache.dirty-cache.allocate)*32<<'\n';
    }
};

static void layout(ostream &out,const vector<Req>&v,const string&tag,
                   const string &kind,int dx,int dy,int skew=0) {
    const bool chen=kind=="chen8";
    const int pitch=dx==32&&kind!="tight1280"?1408:W;
    const int lines=pitch*H/32;
    vector<int> seen((N+1)*lines,-1);
    LRU l1(512,int(seen.size())),l2(4096,int(seen.size()));
    array<array<int,4>,128> sets{};
    u64 bytes=0,pieces=0,cold=0,r8=0,r32=0,unique=0,conflict=0;
    int seq=0;
    for(auto r:v){
        raw(r,[&](int x,int y,int n){
            int tx=(x+skew)/dx,end=(x+skew+n-1)/dx;
            int ty=chen?(2*(y/8)+(y&1)):y/dy;
            bytes+=n;
            pieces+=dx==32?1:end-tx+1;
            for(int i=tx;i<=end;i++){
                int key=r.ref*lines+ty*(pitch/dx)+i;
                int &before=seen[key];
                if(before==seq)continue;
                ++cold;
                if(before<0)++unique;
                if(before<0||seq-before>8)++r8;
                if(before<0||seq-before>32)++r32;
                before=seq;
                l1.touch(key);
                l2.touch(key);
                // Hypothetical 16 KiB four-way set LRU. Keep the same
                // page-relative generation skew for every candidate.
                auto &s=sets[(ty*(pitch/dx)+i+11*(r.ref-1))&127];
                int k=0;
                while(k<4&&s[k]!=key)++k;
                if(k==4){++conflict;--k;}
                for(;k>0;--k)s[k]=s[k-1];
                s[0]=key;
            }
        });
        ++seq;
    }
    out<<tag<<','<<kind<<','<<v.size()<<','<<bytes<<','<<pieces<<','<<cold<<','<<r8<<','<<r32
       <<','<<l1.misses<<','<<l2.misses<<','<<unique<<','<<conflict<<'\n';
}

enum Policy {S_VFIRST,S_MIXED,V_BYTE,H_BYTE,V_CARD,H_CARD,V_PHASE,H_PHASE,BOTH_BYTE};
static const char *label[]={"signed_Vfirst","signed_mixed","clip_V","clip_H","vertical_only",
                            "horizontal_only","vertical_phase","horizontal_phase","clip_both"};
template<class F> void sample(const Req&r,Policy policy,F fn) {
    int a=r.a(),b=r.b(),n=r.n,x=r.x,y=r.y;
    if(policy==S_VFIRST||policy==S_MIXED||policy==BOTH_BYTE){
        if(r.diag()){
            if(policy==BOTH_BYTE)return;
            if(a==2&&b!=2){
                if(policy==S_MIXED){fn(Rect{HOR,x,y-2,n,n+5,false});return;}
                fn(Rect{HOR,x,y+(b==3),n,n,false});
            }
            fn(Rect{V,x-2,y,n+5,n,false});
        } else {
            if(a)fn(Rect{HOR,x,y+(b==3),n,n,!b&&a!=2});
            if(b)fn(Rect{V,x+(a==3),y,n,n,!a&&b!=2});
        }
    } else if(!r.diag()){
        if((policy==V_BYTE||policy==V_CARD||policy==V_PHASE)&&b&&(policy==V_BYTE||!a))
            fn(Rect{policy==V_PHASE?b-1:0,x+(a==3),y,n,n,policy!=V_PHASE&&!a&&b!=2});
        if((policy==H_BYTE||policy==H_CARD||policy==H_PHASE)&&a&&(policy==H_BYTE||!b))
            fn(Rect{policy==H_PHASE?a-1:0,x,y+(b==3),n,n,policy!=H_PHASE&&!b&&a!=2});
    }
}
static bool vertical(Policy p,const Rect& r){
    if(p==S_VFIRST||p==S_MIXED||p==BOTH_BYTE)return r.plane==V;
    return p==V_BYTE||p==V_CARD||p==V_PHASE;
}
static int planes(Policy p){
    if(p==S_VFIRST||p==S_MIXED||p==BOTH_BYTE)return 2;
    return p==V_PHASE||p==H_PHASE?3:1;
}

struct Runs {
    u64 hit=0,requests=0,whole=0,miss_runs=0,hit_runs=0,source_saved=0,restarts=0,blend=0;
    // A vertical miss island loads five rows of halo. Retaining a sliding
    // window across short gaps instead gives a different schedule.
    void add(Rect r,bool vert,unsigned bits){
        int nhit=__builtin_popcount(bits);
        int nstart=__builtin_popcount(bits&~(bits<<1));
        unsigned miss=(~bits)&((1u<<r.h)-1);
        int nmiss=__builtin_popcount(miss&~(miss<<1));
        hit+=nhit*r.w;
        ++requests;
        if(nhit==r.h)++whole;
        hit_runs+=nstart;
        miss_runs+=nmiss;
        if(vert){
            source_saved+=r.w*(nhit+5);
            restarts+=r.w*5*nmiss;
        } else source_saved+=(r.w+5)*nhit;
        if(r.quarter)blend+=r.w*nhit;
    }
};
struct Coverage {
    u64 uses=0,pixel_hit=0,chunk4=0,chunk8=0,rows=0,word_reads=0,word_writes=0,base_bytes=0;
    Runs all,streak4,complete;
};
struct Credit {
    u64 calls=0,samples=0,ideal=0,row=0,run4=0,block=0;
};
using Profile=array<array<array<array<Credit,16>,2>,2>,2>;
using Choices=vector<array<unsigned,2>>;
// Sensitivity case. A reverse liveness walk identifies the last miss
// responsible for each pixel needed by a subsequent complete-row hit.
// Keep those producers only. No realizable validity map is assumed here.
static void oracle(ostream& pressure,const vector<Req>&v,const string&tag,
                   vector<u32>&pending,const Choices&hits){
    fill(pending.begin(),pending.end(),0u);
    Choices needed(v.size());
    for(size_t i=v.size();i-->0;)sample(v[i],S_MIXED,[&](Rect r){
        for(int j=0;j<r.h;++j){
            size_t off=(((v[i].ref*2+r.plane)*H+r.y+j)*(W/32)+r.x/32);
            bool split=(r.x&31)+r.w>32;
            u64 mask=((u64(1)<<r.w)-1)<<(r.x&31);
            u64 live=pending[off];
            if(split)live|=u64(pending[off+1])<<32;
            if(hits[i][r.plane]&(1u<<j))live|=mask;
            else {
                if(live&mask)needed[i][r.plane]|=1u<<j;
                live&=~mask;
            }
            pending[off]=u32(live);
            if(split)pending[off+1]=u32(live>>32);
        }
    });
    check(none_of(pending.begin(),pending.end(),[](u32 x){return x;}),"Missing producer");
    Bus bus;
    for(size_t i=0;i<v.size();++i)sample(v[i],S_MIXED,[&](Rect r){
        bus.base=v[i].ref*Bus::stride;
        bus.finish(v[i],r,2,vertical(S_MIXED,r),hits[i][r.plane],needed[i][r.plane]);
    });
    bus.report(pressure,tag,"future_known");
}
static void profile(ostream&out,const string &tag,Policy p,const Profile &cost){
    for(int hor=0;hor<2;hor++)for(int w:{0,1})for(int avg:{0,1})for(int ph=1;ph<16;ph++){
        auto c=cost[hor][w][avg][ph];
        if(!c.calls)continue;
        out<<tag<<','<<label[p]<<','<<(hor?"H":"V")<<','<<(8<<w)<<','<<avg<<','<<ph<<','
           <<c.calls<<','<<c.samples<<','<<c.ideal<<','<<c.row<<','<<c.run4<<','<<c.block<<'\n';
    }
}
static void cover(ostream &out,ostream& detail,ostream& pressure,const vector<Req>&v,
                  const string&tag,Policy policy){
    // One bit per actual sample. Different starting coordinates may overlap.
    vector<u32> mem(size_t(N+1)*planes(policy)*H*(W/32));
    const int bpp=policy<=S_MIXED?2:1;
    Coverage c;
    Profile cost{};
    Choices hits(policy==S_MIXED?v.size():0);
    unique_ptr<Bus> bus;
    if(policy==S_MIXED||policy==V_BYTE||policy==H_BYTE||policy==BOTH_BYTE)bus=make_unique<Bus>();
    for(size_t index=0;index<v.size();index++){
      auto req=v[index];
      if(bus){
        bus->base=req.ref*Bus::stride;
        if(policy==BOTH_BYTE&&req.diag()){
            raw(req,[&](int x,int y,int n){bus->input(x,y,n,1);});
            continue;
        }
        if(policy==V_BYTE||policy==H_BYTE){
            if(req.diag()||!(policy==V_BYTE?req.b():req.a())){
                raw(req,[&](int x,int y,int n){bus->input(x,y,n,1);});
                continue;
            }
            // An odd/odd prediction still needs the complementary axis.
            if(req.a()&&req.b()){
                if(policy==V_BYTE)bus->input(req.x-2,req.y+(req.b()==3),req.n+5,req.n);
                else bus->input(req.x+(req.a()==3),req.y-2,req.n,req.n+5);
            }
        }
        bus->begin(req.ref,planes(policy));
      }
      sample(req,policy,[&](Rect r){
        const bool vert=vertical(policy,r);
        auto& tally=cost[!vert][req.n==16][req.avg][req.p];
        ++tally.calls;
        tally.samples+=r.w*r.h;
        c.uses+=r.w*r.h;
        c.rows+=r.h;
        c.base_bytes+=vert?r.w*(r.h+5):(r.w+5)*r.h;
        unsigned bits=0;
        for(int j=0;j<r.h;++j){
            size_t offset=(((req.ref*planes(policy)+r.plane)*H+r.y+j)*(W/32)+r.x/32);
            int shift=r.x&31;
            bool split=shift+r.w>32;
            u64 prior=mem[offset];
            if(split)prior|=u64(mem[offset+1])<<32;
            u32 mask=(1u<<r.w)-1,part=u32(prior>>shift)&mask;
            c.pixel_hit+=__builtin_popcount(part);
            tally.ideal+=__builtin_popcount(part);
            c.word_reads+=1+split;
            if(bus)bus->flags(r.plane,r.x,r.y+j,r.w,false);
            // No partial chunk accepted. A diagonal's odd tail only enters
            // the pixel and complete-row results.
            for(int k=0;k+4<=r.w;k+=4)if(((part>>k)&15)==15)c.chunk4+=4;
            for(int k=0;k+8<=r.w;k+=8)if(((part>>k)&255)==255)c.chunk8+=8;
            if(part==mask){bits|=1u<<j;continue;}
            c.word_writes+=1+split;
            if(bus)bus->flags(r.plane,r.x,r.y+j,r.w,true);
            const u64 after=prior|(u64(mask)<<shift);
            mem[offset]=u32(after);
            if(split)mem[offset+1]=u32(after>>32);
        }
        c.all.add(r,vert,bits);
        auto anchor=bits&(bits>>1)&(bits>>2)&(bits>>3);
        auto streak=anchor|(anchor<<1)|(anchor<<2)|(anchor<<3);
        c.streak4.add(r,vert,streak);
        c.complete.add(r,vert,bits==(1u<<r.h)-1?bits:0);
        tally.row+=__builtin_popcount(bits)*r.w;
        tally.run4+=__builtin_popcount(streak)*r.w;
        tally.block+=(bits==(1u<<r.h)-1?1:0)*r.w*r.h;
        if(policy==S_MIXED)hits[index][r.plane]=bits;
        if(bus)bus->finish(req,r,bpp,vert,bits);
      });
    }
    if(bus)bus->report(pressure,tag,label[policy]);
    bus.reset();
    if(policy==S_MIXED)oracle(pressure,v,tag,mem,hits);
    auto emit=[&](const char *method,const Runs& x){
        out<<tag<<','<<label[policy]<<','<<method<<','<<planes(policy)<<','<<bpp<<','<<x.requests<<','
           <<c.rows<<','<<c.uses<<','<<c.pixel_hit<<','<<c.chunk4<<','<<c.chunk8<<','<<x.hit<<','
           <<x.whole<<','<<x.hit_runs<<','<<x.miss_runs<<','<<c.base_bytes<<','
           <<(int64_t(x.source_saved)-int64_t(x.restarts))<<','<<x.blend<<','
           <<c.word_reads<<','<<c.word_writes<<'\n';
    };
    emit("row",c.all);
    emit("run4",c.streak4);
    emit("block",c.complete);
    profile(detail,tag,policy,cost);
}

// Stripe validity is perpendicular to the filter. One group of G adjacent
// columns per bit for V and G rows per bit for H. An update sets bits only
// for fully contained stripes. Hits must cover all touching stripes.
struct Stripe {
    u64 requests=0,samples=0,reads=0,writes=0,hits=0,whole=0,blend=0,saved=0,stored=0;
};
static void stripe(ostream&out,const vector<Req>&v,const string&tag,Policy p,int g,int mode){
    static const char* gate[]={"all","first3","put","half_put","age1"};
    const bool vert=p==V_BYTE;
    const int groups=(vert?W:H)/g,words=((vert?H:W)+31)/32;
    vector<u32> map((N+1)*groups*words);
    Stripe stat[2][2][16]{};
    for(auto req:v)sample(req,p,[&](Rect r){
        Stripe &s=stat[req.n==16][req.avg][req.p];
        int a=vert?r.x:r.y,b=vert?r.y:r.x,n=req.n;
        ++s.requests;
        s.samples+=n*n;
        bool admit=!mode||(mode==1&&req.now-req.ref<=3)||(mode==2&&!req.avg)
                         ||(mode==3&&!req.avg&&req.p==(vert?8:2))||(mode==4&&req.now-req.ref==1);
        bool full=true;
        const bool split=(b&31)+n>32;
        const u64 needed=((u64(1)<<n)-1)<<(b&31);
        // Each stripe is distinct in this request. Newly written validity
        // cannot satisfy any of the remaining tests for the same block.
        for(int j=a/g;j<=(a+n-1)/g;++j){
            size_t i=(req.ref*groups+j)*words+b/32;
            u64 old=map[i];if(split)old|=u64(map[i+1])<<32;
            s.reads+=1+split;
            if((old&needed)==needed)continue;
            full=false;
            if(!admit)break;
            if(j*g<a||(j+1)*g>a+n)continue;
            const u64 changed=old|needed;
            map[i]=u32(changed);
            if(split)map[i+1]=u32(changed>>32);
            s.writes+=1+split;
            s.stored+=n*g;
        }
        if(full){
            s.hits+=n*n;
            ++s.whole;
            s.saved+=n*(n+5);
            if(r.quarter)s.blend+=n*n;
        }
    });
    for(int w:{0,1})for(int avg:{0,1})for(int phase=1;phase<16;phase++){
        auto s=stat[w][avg][phase];
        if(!s.requests)continue;
        out<<tag<<','<<label[p]<<','<<g<<','<<gate[mode]<<','<<(8<<w)<<','<<avg<<','<<phase<<','
           <<groups*words*4<<','<<s.requests<<','<<s.samples<<','<<s.reads<<','<<s.writes<<','
           <<s.stored<<','<<s.hits<<','<<s.whole<<','<<s.blend<<','<<s.saved<<'\n';
    }
}

// Canonical clipped tiles. A cache miss computes the entire aligned tile.
// Unlimited capacity keeps a byte-validity map. Finite stores use
// direct-mapped, generation-tagged slots and the same aligned fill.
static void cache(ostream &out,const vector<Req>&v,const string&tag,
                  Policy p,int dx,int dy,int capacity){
    const int per=W/dx*(H/dy),area=dx*dy;
    const int slots=capacity?capacity/area:(N+1)*per;
    vector<u32> keys(slots,0);
    const bool vert=p==V_BYTE;
    u64 probes=0,fills=0,full=0,uses=0,hit=0,blend=0,base=0,gather=0,requests=0;
    u64 source=0,generated=0;
    for(auto req:v)sample(req,p,[&](Rect r){
        int hits=0;
        ++requests;
        uses+=r.w*r.h;
        base+=vertical(p,r)?r.w*(r.h+5):(r.w+5)*r.h;
        for(int y=r.y/dy;y<=(r.y+r.h-1)/dy;y++)for(int x=r.x/dx;x<=(r.x+r.w-1)/dx;x++){
            const int a=min(r.x+r.w,(x+1)*dx)-max(r.x,x*dx);
            const int b=min(r.y+r.h,(y+1)*dy)-max(r.y,y*dy);
            const u32 key=u32(req.ref*per+y*(W/dx)+x);
            const int slot=capacity?int((key*2654435761u)>>(32-__builtin_ctz(unsigned(slots)))):int(key);
            ++probes;
            gather+=b;
            if(keys[slot]==key)hits+=a*b;
            else{
                // Omit invalid tap centers from boundary fills. Later
                // eligible calls cannot ask for those border positions.
                int tw=vert?dx:min(W-3,(x+1)*dx)-max(2,x*dx);
                int th=vert?min(H-3,(y+1)*dy)-max(2,y*dy):dy;
                check(tw>=a&&th>=b,"Clipped tile does not cover request");
                source+=vert?tw*(th+5):(tw+5)*th;
                generated+=tw*th;
                ++fills;keys[slot]=key;
            }
        }
        hit+=hits;
        full+=hits==r.w*r.h;
        if(r.quarter)blend+=hits;
    });
    out<<tag<<','<<label[p]<<','<<dx<<','<<dy<<','<<capacity<<','<<requests<<','<<uses<<','
       <<probes<<','<<fills<<','<<full<<','<<hit<<','<<base<<','<<source<<','
       <<generated<<','<<blend<<','<<gather<<'\n';
}

int main(int argc,char **argv)try{
    if(argc!=3)return 2;
    const fs::path src(argv[1]),out(argv[2]);
    for(auto name:{"geometry","layout","coverage","clipped","phase","credit","stripes","pressure"})
        check(!fs::exists(out/(string(name)+".csv")),"Output already exists");
    ofstream shape(out/"geometry.csv"),foot(out/"layout.csv"),coverage(out/"coverage.csv"),
             tiles(out/"clipped.csv"),phases(out/"phase.csv"),
             credit(out/"credit.csv"),stripes(out/"stripes.csv"),pressure(out/"pressure.csv");
    check(shape&&foot&&coverage&&tiles&&phases&&credit&&stripes&&pressure,"Output folder");
    shape<<"trace,frames,requests,refs,max_live,max_age,pixels,vertical,horizontal,odd_odd,diagonal\n";
    foot<<"trace,layout,requests,support_bytes,fragments,cold,after8,after32,lru512,lru4096,unique,set4\n";
    coverage<<"trace,policy,method,planes,bpp,requests,rows,samples,ideal,chunk4,chunk8,hits,whole,hit_runs,miss_runs,raw,source_saved,integer_read,mask_reads,mask_updates\n";
    tiles<<"trace,policy,width,height,capacity,requests,samples,probes,fills,whole,hits,raw,fill_source,generated,integer_read,fragments\n";
    phases<<"trace,op,width,x,y,calls\n";
    credit<<"trace,policy,axis,width,avg,phase,calls,samples,ideal,row,run4,block\n";
    stripes<<"trace,policy,group,admit,width,avg,phase,map_bytes,calls,samples,reads,writes,stored,hits,whole,blend,saved\n";
    pressure<<"trace,policy,raw,derived,mask,alloc,dirty,traffic_B,no_alloc_B\n";
    for(string tag:{"match24","match25"}){
        auto v=read(src/(tag+".requests"));
        int last[N+1]{},refs=0,maxage=0,live=0;
        u64 sums[4]{},pixels=0;
        unsigned counts[2][2][16]{};
        for(auto r:v){
            last[r.ref]=r.now;maxage=max(maxage,r.now-r.ref);
            sums[r.diag()?3:!r.a()?0:!r.b()?1:2]+=r.n*r.n;
            pixels+=r.n*r.n;
            ++counts[r.avg][r.n==16][r.p];
        }
        for(int k=1;k<=N;k++){
            refs+=!!last[k];int n=0;
            for(int i=1;i<k;i++)n+=last[i]>=k;
            live=max(live,n);
        }
        for(int op=0;op<2;op++)for(int size:{1,0})for(int p=1;p<=15;p++)
            phases<<tag<<','<<(op?"avg":"put")<<','<<(size?16:8)<<','<<p%4<<','<<p/4<<','<<counts[op][size][p]<<'\n';
        shape<<tag<<','<<N<<','<<v.size()<<','<<refs<<','<<live<<','<<maxage<<','<<pixels;
        for(auto value:sums)shape<<','<<value;
        shape<<'\n';
        layout(foot,v,tag,"raster",32,1);
        layout(foot,v,tag,"tight1280",32,1);
        layout(foot,v,tag,"raster16",32,1,16);
        layout(foot,v,tag,"chen8",8,4);
        layout(foot,v,tag,"tile8x4",8,4);
        layout(foot,v,tag,"tile16x2",16,2);
        layout(foot,v,tag,"tile4x8",4,8);
        for(Policy p:{S_VFIRST,S_MIXED,V_BYTE,H_BYTE,V_CARD,H_CARD,V_PHASE,H_PHASE,BOTH_BYTE})
            cover(coverage,credit,pressure,v,tag,p);
        for(Policy p:{V_BYTE,H_BYTE}){
            for(int group:{1,4,8,16})for(int mode=0;mode<5;mode++)
                stripe(stripes,v,tag,p,group,mode);
            for(int n:{4,8,16,32})cache(tiles,v,tag,p,n,n==32?16:n,0);
            for(int lim:{0,32768,131072,524288,2097152}){
                cache(tiles,v,tag,p,8,4,lim);
                cache(tiles,v,tag,p,16,8,lim);
            }
        }
        cout<<tag<<" "<<v.size()<<" requests"<<endl;
    }
    return 0;
}catch(const exception& err){
    cerr<<err.what()<<'\n';
    return 3;
}
