// Two discharge tracks share a press. Time labels refer to a state before the stroke.
#pragma once
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <map>
#include <tuple>
#include <vector>
namespace bench {
constexpr int LIMIT = 2048;
struct S {
    int phase, backlog, wait, belt, l, r, gate;
    bool operator==(const S& o) const {
        return phase==o.phase && backlog==o.backlog && wait==o.wait &&
            belt==o.belt && l==o.l && r==o.r && gate==o.gate;
    }
    S mirror() const { return {phase, backlog, wait, belt, r, l, -gate}; }
    uint64_t key() const {
        assert(phase>=0 && phase<32 && backlog>=0 && backlog<=LIMIT &&
               belt>=0 && belt<65536 && l>=0 && l<32 && r>=0 && r<32 &&
               gate>=-15 && gate<=15 && (wait==0 || wait==1));
        return phase | (uint64_t(backlog)<<5) | (uint64_t(wait)<<17) |
            (uint64_t(belt)<<18) | (uint64_t(l)<<34) |
            (uint64_t(r)<<39) | (uint64_t(gate+15)<<44);
    }
};

struct Event {
    int x, hit, near, far, twin, inL, inR, outL, outR, spillL, spillR;
};

struct Bench {
    int n, word, d, c, h, a, b, len, bits, weight;
    Bench(int n_, int w_, int d_, int c_, int h_) :
        n(n_),word(w_),d(d_),c(c_),h(h_),a(1+std::max(0,-d)),
        b(1+std::max(0,d)),len(std::max(a,b)),bits((1<<len)-1),weight(__builtin_popcount(w_)) {}
    int x(int t) const {return (word>>((t%n+n)%n))&1;}
    bool primitive() const {
        for (int s=1; s<n; ++s)
            if (((word<<s)|(word>>(n-s)))% (1<<n) == word) return false;
        return true;
    }
    int initial(S& z) const {
        int q=0, peak=0, prev=0;
        for(int t=-2*n; t<0; ++t){
            q=std::max(0,q+x(t-b)-x(t-a));
            if (t==-n-1) prev=q;
            if (t>=-n) peak=std::max(peak,q);
        }
        assert(q==prev);
        int belt=0;
        for (int k=len;k>=1;--k) belt=2*belt+x(-k);
        z={0,0,0,belt,q,q,0};
        return peak;
    }
    // links bit 0 and bit 1 select which rods respond to the actual press.
    S step(S u, Event& e, int links=1, bool cart=true) const {
        e.x=x(u.phase);
        e.hit=int(!u.wait && u.backlog+e.x>0);
        e.near=(u.belt>>(a-1))&1;
        e.far=(u.belt>>(b-1))&1;
        e.twin=x(u.phase-b);
        e.inL=u.gate<h ? ((links&1)?e.far:e.twin) : 0;
        e.inR=u.gate>-h ? ((links&2)?e.far:e.twin) : 0;
        u.l+=e.inL; u.r+=e.inR;
        e.outL=e.near && u.l>0; e.outR=e.near && u.r>0;
        u.l-=e.outL; u.r-=e.outR;
        e.spillL=u.l>c; e.spillR=u.r>c;
        u.l-=e.spillL; u.r-=e.spillR;
        u.gate=std::clamp(u.gate+e.spillL-e.spillR,-h,h);
        u.backlog+=e.x-e.hit;
        u.wait=cart && e.outL && e.outR;
        u.belt=(u.belt*2+e.hit)&bits;
        u.phase=(u.phase+1)%n;
        return u;
    }
};

// Exact states are stored. No equality decision relies on the slot index.
struct Track {
    S s[LIMIT+1];
    Event e[LIMIT];
    int first=0, end=0;
    int seen[8192]={}, where[8192]={}, serial=0;
    uint64_t states[8192]={};
    bool run(const Bench& b, S z, int links=1, bool cart=true) {
        ++serial;
        for (int t=0;t<=LIMIT;++t) {
            s[t]=z;
            uint64_t k=z.key();
            unsigned j=unsigned((k*11400714819323198485ull)>>51);
            while (seen[j]==serial && states[j]!=k) j=(j+1)&8191;
            if (seen[j]==serial) {
                first=where[j]; end=t;
                assert(z==s[first]);
                return true;
            }
            if (t==LIMIT) break;
            seen[j]=serial; states[j]=k; where[j]=t;
            z=b.step(z,e[t],links,cart);
        }
        first=end=LIMIT;
        return false;
    }
};
} // namespace bench
