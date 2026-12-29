// A second implementation. Store actual future deliveries in two separate shift
// registers. Sample for exact recurrence only at returns of the exogenous period,
// then find the first identical pair by binary search.
#pragma once
#include <algorithm>
#include <array>
#include <cassert>
#include <iostream>
#include <vector>

namespace arrivals {
constexpr int CUTOFF=16384;
struct Config {
    int n,mask,d,c,h,a,b,total;
    Config(int n_,int w,int d_,int cap,int radius) :
        n(n_),mask(w),d(d_),c(cap),h(radius),a(d<0?1-d:1),b(a+d),total(0) {
        for(int k=0;k<n;k++) total+=cam(k);
    }
    int cam(int t) const {
        while(t<0) t+=n;
        return (mask>>(t%n))&1;
    }
    bool unique() const {
        for (int k=1;k<n;k++) if(n%k==0) {
            int j=0; while(j<n && cam(j)==cam(j+k)) ++j;
            if(j==n) return false;
        }
        return total+total<n;
    }
    int cog() const {
        int low=mask, val=mask;
        for (int k=1;k<n;k++) {
            val=(val>>1) + ((val&1)<<(n-1));
            low=std::min(low,val);
        }
        return low;
    }
    int line(int distance) const {
        int sum=0;
        for(int i=0;i<distance;i++) sum+=cam(i-distance)<<i;
        return sum;
    }
};

struct Frame {
    int due1,due2,jobs,occupied,l,r,pos;
    bool operator==(const Frame& x) const {
        return due1==x.due1 && due2==x.due2 && jobs==x.jobs && occupied==x.occupied &&
               pos==x.pos && l==x.l && r==x.r;
    }
    Frame swap() const { return {due1,due2,jobs,occupied,r,l,-pos}; }
};
struct Tick {
    int supply,work,near,real,outside,left,right,dl,dr,ol,orr;
};
inline Frame initial(const Config& b,int& cap) {
    // Minimal periodic stock is the largest positive net addition over an interval
    // ending just before the current instant.
    int delta=0,need=0,low=0;
    for(int j=b.n-1;j>=0;--j){
        delta+=b.cam(j-b.b)-b.cam(j-b.a);
        need=std::max(need,delta);
        low=std::min(low,delta);
    }
    assert(delta==0);
    cap=need-low;
    return {b.line(b.a),b.line(b.b),0,0,need,need,0};
}
inline Frame advance(const Config& b, const Frame& f, Tick& t, int x, int other, int threshold){
    int supply=f.jobs+x;
    int free=int(!f.occupied);
    int made=std::min(supply,free);
    int collect=f.due1%2, cargo=f.due2%2;
    int a=f.pos==b.h?0:cargo, r=f.pos==-b.h?0:other;
    int u=f.l+a-collect, v=f.r+r-collect;
    int sentL=collect && u>=0, sentR=collect && v>=0;
    int tooL=u>b.c, tooR=v>b.c;
    int q=std::min(b.h,std::max(-b.h,f.pos+tooL-tooR));
    t={x,made,collect,cargo,other,a,r,sentL,sentR,tooL,tooR};
    return {f.due1/2+(made<<(b.a-1)),f.due2/2+(made<<(b.b-1)),supply-made,
            int(sentL+sentR>=threshold),std::clamp(u,0,b.c),std::clamp(v,0,b.c),q};
}

struct Track {
    std::vector<Frame> f;
    std::vector<Tick> tick;
    int pre=0,last=0;
    int size() const {return last-pre;}
    template <typename Driver>
    bool run(const Config& b, Frame state, int t0, int clock, int threshold, Driver ref, int limit){
        assert(clock%b.n==0);
        f.clear();tick.clear();
        for(int j=0;j<limit+clock;++j){
            f.push_back(state);
            if(j%clock==0){
                for(int i=j-clock;i>=0;i-=clock) if(f[i]==state){
                    int p=j-i, l=-1, h=i;
                    while(h-l>1){
                        int m=(l+h)/2;
                        if(f[m]==f[m+p]) h=m; else l=m;
                    }
                    if(h+p>limit){pre=last=limit;return false;}
                    pre=h; last=h+p;
                    return true;
                }
            }
            Tick t;
            state=advance(b,state,t,b.cam(t0+j),ref(t0+j),threshold);
            tick.push_back(t);
        }
        pre=last=limit;return false;
    }
    int choice(const Config& b) const {
        if(!size()) return 3;
        int k=f[pre].pos;
        if(k!=-b.h && k!=b.h) return 2;
        int l=0,r=0;
        for(int t=pre;t<last;++t){
            if(f[t].pos!=k) return 2;
            l+=tick[t].dl; r+=tick[t].dr;
        }
        int demand=b.total*(size()/b.n);
        if(k<0 && r==0 && l==demand) return 0;
        if(k>0 && l==0 && r==demand) return 1;
        return 2;
    }
    bool mirrored_target(const Track& target, int offset, int n) const {
        // This path starts after a change of wiring, in coordinates in which
        // the responsive side is again left. Align the exogenous wheel, too.
        if(!size() || size()!=target.size()) return false;
        for (int k=target.pre;k<target.last;k++) if((k-offset-pre)%n==0 && f[pre]==target.f[k])
            return true;
        return false;
    }
};
} // namespace arrivals
