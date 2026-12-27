// Independent scan: change one edge per step. For every possible ratio or gap between
// adjacent breakpoints, retain the truth set of each ordinal assertion simultaneously.
#include <algorithm>
#include <bitset>
#include <cstdint>
#include <iostream>
#include <set>
#include <vector>

struct Slope {
    int a,b;
    bool operator<(Slope y) const { return a*y.b < b*y.a; }
};

using Set=std::bitset<512>;
static Set good[2][57][57];
struct Claim {
    unsigned x,y;
    int tied;
    int delta(unsigned graph) const {
        return __builtin_popcount(graph & y)-__builtin_popcount(graph & x)+28;
    }
};

int main() {
    std::ios::sync_with_stdio(false);
    int begin,through,count;
    if (!(std::cin>>begin>>through>>count) || begin!=0 || through!=(1<<28) || count!=2) return 1;
    std::vector<Claim> checks[2];
    int bound=0;
    for (auto &check:checks) {
        int length;
        if (!(std::cin>>length) || length<1 || length>144) return 2;
        for (int j=0;j<length;++j) {
            Claim c{};
            if (!(std::cin>>c.x>>c.y>>c.tied) || (c.tied!=0 && c.tied!=1) ||
                c.x>=(1u<<28) || c.y>=(1u<<28)) return 3;
            bound=std::max({bound,__builtin_popcount(c.x),__builtin_popcount(c.y)});
            check.push_back(c);
        }
        std::reverse(check.begin(),check.end());
        std::stable_sort(check.begin(),check.end(),[](Claim x,Claim y){return x.tied>y.tied;});
    }
    // Every nonconstant comparison can change sign only at a ratio from this list.
    std::set<Slope> breaks;
    for(int n=2;n<=bound;++n) for(int d=1;d<n;++d) breaks.insert({n,d});
    Slope prior{1,1};
    std::vector<Slope> probes;
    for (Slope q:breaks) {
        probes.push_back({prior.a+q.a,prior.b+q.b});
        probes.push_back(q);
        prior=q;
    }
    probes.push_back({prior.a+1,prior.b});
    if(probes.size()>Set().size()) return 4;
    std::cout<<"probes";
    Set possible{};
    for(std::size_t i=0;i<probes.size();++i) {
        Slope ratio=probes[i];
        std::cout<<' '<<ratio.a<<'/'<<ratio.b;
        possible.set(i);
        for(int a=-bound;a<=bound;++a) for(int b=-bound;b<=bound;++b) {
            const int value=ratio.a*a+ratio.b*b;
            good[1][a+28][b+28].set(i,value==0);
            good[0][a+28][b+28].set(i,value>0);
        }
    }
    std::cout<<'\n';
    int u[28],v[28];
    for(int i=0,index=0;i<8;++i) for(int j=i+1;j<8;++j,++index) {
        u[index]=i;
        v[index]=j;
    }
    unsigned neighbors[8]={};
    for(unsigned turn=0;turn<(1u<<28);++turn) {
        unsigned direct=turn^(turn>>1);
        if(turn) {
            int idx=__builtin_ctz(turn);
            neighbors[u[idx]]^=1u<<v[idx];
            neighbors[v[idx]]^=1u<<u[idx];
        }
        unsigned other=0;
        for(int k=0;k<28;++k)
            other |= unsigned(bool(neighbors[u[k]] & neighbors[v[k]]))<<k;
        other &= ~direct;
        for(int t=0;t<2;++t) {
            Set valid=possible;
            for(const Claim &c:checks[t]) {
                valid &= good[c.tied][c.delta(direct)][c.delta(other)];
                if (valid.none()) break;
            }
            if(valid.any()) std::cout<<t<<' '<<direct<<' '<<valid<<'\n';
        }
    }
    std::cout<<"done "<<through<<"\n";
    return std::cout?0:5;
}
