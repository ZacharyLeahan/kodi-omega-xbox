// SPDX-License-Identifier: GPL-2.0-or-later
// Offline upper bounds on reuse of signed, unrounded luma intermediates.
// Build with g++ -std=c++17 -O3 locality.cpp -o locality, run with .requests files.
#include <algorithm>
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <vector>
#include <stdexcept>
using namespace std;
struct Request { uint32_t key,epoch; };
struct Stat {
    uint64_t total=0,same=0,any=0;
    void update(uint32_t &slot,uint32_t id,int n){
        total+=n;
        if(slot==id)same+=n;
        if(uint16_t(slot)==uint16_t(id))any+=n;
        slot=id;
    }
};
constexpr int stride=1344,height=768,span=stride*height;
struct Model {
    vector<uint32_t> pixels=vector<uint32_t>(2*span);
    vector<uint32_t> tiles=vector<uint32_t>(4*span);
    Stat sample,quad;
    uint64_t mx=0,diag=0,outputs=0;
    void rect(int plane,int x,int y,int w,int h,uint32_t id) {
        x+=8;y+=8;
        if(x<0||y<0||x+w>stride||y+h>height||!uint16_t(id))throw runtime_error("bad area");
        for(int j=0;j<h;++j)for(int i=0;i<w;++i)
            sample.update(pixels[plane*span+(y+j)*stride+x+i],id,1);
        // 4x4 tiles anchored at requested origin, no over-read. Last
        // single row or column has its own type, and counts by useful area.
        for(int j=0;j<h;j+=4)for(int i=0;i<w;i+=4){
            int n=min(4,w-i)*min(4,h-j);
            if(n!=4&&n!=16)throw runtime_error("shape");
            quad.update(tiles[(plane*2+(n==4))*span+(y+j)*stride+x+i],id,n);
        }
    }
    void add(Request r,bool swap) {
        int x=r.key&2047,y=(r.key>>11)&1023,w=r.key&(1u<<25)?16:8;
        int a=(r.key>>21)&3,b=(r.key>>23)&3;
        outputs+=w*w;
        if((a==2&&b)||(b==2&&a)){
            diag+=w*w;
            if(a==2&&b!=2){
                mx+=w*w;
                if(swap){rect(0,x,y-2,w,w+5,r.epoch);return;}
                rect(0,x,y+(b==3),w,w,r.epoch);
            }
            rect(1,x-2,y,w+5,w,r.epoch);
        }else {
            if(a)rect(0,x,y+(b==3),w,w,r.epoch);
            if(b)rect(1,x+(a==3),y,w,w,r.epoch);
        }
    }
};
int main(int argc,char **argv) {
    cout<<"trace,frames,requests,lost,order,output_pixels,diag_pixels,phase6_14_pixels,first_pass_samples,same_picture,immutable_ref,tiles_same_picture,tiles_immutable_ref\n";
    for(int k=1;k<argc;k++){
        ifstream f(argv[k],ios::binary);
        uint32_t hdr[4];
        if(!f.read((char*)hdr,16)||hdr[0]>10000000||hdr[3]!=1||hdr[2]>65535)throw runtime_error("header");
        vector<Request> data(hdr[0]);
        if(!f.read((char*)data.data(),8*hdr[0])||f.peek()!=EOF)throw runtime_error("length");
        // References can alternate within a frame. Group by immutable ref
        // allocation, maintaining decode order within each generation.
        stable_sort(data.begin(),data.end(),[](Request a,Request b){return uint16_t(a.epoch)<uint16_t(b.epoch);});
        for(bool swap:{false,true}){
            Model m;
            for(auto r:data)m.add(r,swap);
            cout<<filesystem::path(argv[k]).stem().string()<<','<<hdr[2]<<','<<hdr[0]<<','<<hdr[1]<<','
                <<(swap?"mixed_H_first":"V_first")<<','<<m.outputs<<','<<m.diag<<','<<m.mx<<','
                <<m.sample.total<<','<<m.sample.same<<','<<m.sample.any<<','<<m.quad.same<<','<<m.quad.any<<'\n';
        }
    }
}
