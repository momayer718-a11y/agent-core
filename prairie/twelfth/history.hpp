#pragma once
#include "bench.hpp"

namespace bench {
// The only changed motion for the third study. Cart occupancy depends on either load.
inline S loaded(const Bench& b, S s, Event& e, int wiring=1){
    s=b.step(s,e,wiring,false);
    s.wait = e.outL || e.outR;
    return s;
}

struct Path : Track {
    int lookup(S z) const {
        uint64_t k=z.key();
        unsigned j=unsigned((k*11400714819323198485ull)>>51);
        while (seen[j]==serial && states[j]!=k) j=(j+1)&8191;
        if(seen[j]!=serial) return -1;
        assert(z==s[where[j]]);
        return where[j];
    }
    template <class Rule>
    bool follow(S z, Rule next){
        ++serial;
        for(int i=0;i<=LIMIT;++i){
            s[i]=z;
            uint64_t k=z.key();
            unsigned j=unsigned((k*11400714819323198485ull)>>51);
            while(seen[j]==serial && states[j]!=k) j=(j+1)&8191;
            if(seen[j]==serial){
                first=where[j]; end=i;
                assert(s[first]==s[end]);
                return true;
            }
            if(i==LIMIT) break;
            seen[j]=serial; states[j]=k; where[j]=i;
            z=next(z,e[i]);
        }
        first=end=LIMIT;
        return false;
    }

    int code(const Bench& b) const {
        if(first==end) return 3;
        int g=s[first].gate;
        if(std::abs(g)!=b.h) return 2;
        int l=0,r=0;
        for(int j=first; j<end; ++j){
            if(s[j].gate!=g) return 2;
            l+=e[j].outL; r+=e[j].outR;
        }
        if((l+r)*b.n!=(end-first)*b.weight || (g<0 ? r : l)) return 2;
        return g>0;
    }
    int epoch(const Path& dest) const {
        // First contact with the target loop, not mere equality of the shutter.
        if(first==end || end-first != dest.end-dest.first) return -1;
        int j=dest.lookup(s[first]);
        if(j<dest.first) return -1;
        return first;
    }
    bool old_clock() const {
        if(first==end) return false;
        for(int j=first;j<end;++j) if(e[j].hit!=e[j].x) return false;
        return true;
    }
};
inline int rotate(int n,int word,int k){
    return ((word<<k)|(word>>(n-k)))&((1<<n)-1);
}
inline int rep(int n,int word){
    int m=word;
    for(int i=1;i<n;++i) m=std::min(m,rotate(n,word,i));
    return m;
}
} // namespace bench
