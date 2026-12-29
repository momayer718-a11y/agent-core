// Scan dry starts. Input rows are seed, heavy mask, light mask, lifetime.
// The only output is counts and a representative for each qualifying cycle.
#include <array>
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <map>
#include <vector>

using U = std::uint64_t;
using Bits = __uint128_t;
using Film = std::array<unsigned char, 6>;
constexpr int limit = 32768, horizon = 78;
struct State {
    int x, z;
    Film q;
    U id() const {
        U sum = z*6+x;
        for (int t : q) sum = (sum<<6) | t;
        return sum;
    }
    bool aligned() const { return z/4 == (x+3)%6; }
    bool hit() const { return q[x] && aligned(); }
};
struct Move { int z, edge; };
struct Board {
    Move go[144];
    explicit Board(U mask) {
        for (int z=0;z<144;++z) {
            int y=z/24, x=(z/4)%6;
            int d=(z%4)^((mask>>(z/4))&1?1:3);
            int r=(y+(d==1)-(d==3)+6)%6, c=(x+(d==0)-(d==2)+6)%6;
            go[z]={24*r+4*c+d, y||r?-1:(d==0?x:c)};
        }
    }
};
void step(State& s, const Board& b, int life, int extra=-1, int block=-1) {
    auto m=b.go[s.z];
    s.z=m.z;
    s.x=(s.x+1)%6;
    for (auto& t:s.q) t-=t!=0;
    if (extra>=0) s.q[extra]=life;
    if (m.edge>=0 && m.edge!=block) s.q[m.edge]=life;
}
struct Path {
    U cells=0;
    Bits wet=0, here=0;
    State at[horizon];
    void init(int z, const Board& road, int life) {
        cells=wet=here=0;
        State s={0,z,{}};
        for (int t=0;t<horizon;++t) {
            cells|=U(1)<<(s.z/4);
            if (s.q[s.x]) wet|=Bits(1)<<t;
            if (s.aligned()) here|=Bits(1)<<t;
            at[t]=s;
            step(s,road,life);
        }
    }
};
static Path ha[144],lb[144];
static U keys[limit];
static State trace[limit];
enum Mode { Base, Miss, Mute, Dry, Stop };
// Return 1 on a gap, 0 after proving continuity, -1 on censoring.
int run(const Board& plain,const Board& flip,int life,int target,State s,int last,
        Mode mode,std::vector<State>* loop=nullptr) {
    for (int t=0;t<limit;++t) {
        bool on=s.hit();
        if ((!t && mode==Miss) || (s.x==target && ((t && mode==Mute)||mode==Stop))) on=false;
        step(s,on?flip:plain,life,t?-1:last,mode==Dry?target:-1);
        if (!s.q[target]) return 1;
        U key=s.id();
        for (int j=t-6;j>=0;j-=6) if (keys[j]==key) {
            if (loop) loop->assign(trace+j,trace+t);
            return 0;
        }
        keys[t]=key;
        if (loop) trace[t]=s;
    }
    return -1;
}
struct Count { int target,heavy,light,hit,period,number; };
int first(Bits u) {
    return U(u)?__builtin_ctzll(U(u)):64+__builtin_ctzll(U(u>>64));
}
void scan(int seed,U maskA,U maskB,int life) {
    Board a(maskA), b(maskB), flip(~maskB);
    Bits prior[horizon]={};
    for (int t=6;t<horizon;++t) prior[t]=prior[t-6]|(Bits(1)<<(t-6));
    for (int i=0;i<144;++i) {
        ha[i].init(i,a,life);
        lb[i].init(i,b,life);
    }
    int eligible=0, kept=0, active=0, strong=0, every=0, unknown=0;
    std::map<std::pair<int,U>,int> seen;
    std::vector<Count> labels;
    std::vector<State> cycle;
    for (int i=0;i<144;++i) {
        auto& h=ha[i];
        if (!h.wet) continue;
        for (int j=0;j<144;++j) {
            auto& l=lb[j];
            Bits encounters=l.here & (h.wet|l.wet);
            if (!encounters) continue;
            int t=first(encounters), x=t%6;
            if ((h.wet & prior[t]) || (l.cells & ((1U<<x)|(1U<<((x+1)%6))))) continue;
            ++eligible;
            State s=l.at[t];
            for (int f=0;f<6;++f) s.q[f]=std::max(s.q[f],h.at[t].q[f]);
            int last=a.go[h.at[t].z].edge;
            assert(s.hit() && !l.at[t].q[x] && h.at[t].q[x]);
            int gap=run(b,flip,life,x,s,last,Base,&cycle);
            if (gap<0) { ++unknown; continue; }
            if (gap) continue;
            ++kept;
            bool uses=false;
            U key=~U(0);
            for (auto& z:cycle) {
                uses=uses || (z.x==x && z.hit());
                key=std::min(key,z.id());
            }
            if (!uses) continue;
            ++active;
            int result=1;
            for (auto m:{Miss,Mute,Dry})
                result=std::min(result,run(b,flip,life,x,s,last,m));
            if (result<0) { ++unknown; continue; }
            if (!result) continue;
            ++strong;
            for (auto& z:cycle) if (z.x==x && z.hit())
                for (auto m:{Miss,Stop,Dry})
                    result=std::min(result,run(b,flip,life,x,z,-1,m));
            if (result<0) { ++unknown; continue; }
            if (!result) continue;
            ++every;
            auto pos=seen.emplace(std::make_pair(x,key),int(labels.size()));
            if (pos.second) labels.push_back({x,i,j,t+1,int(cycle.size()),0});
            ++labels[pos.first->second].number;
        }
    }
    std::cout<<"S "<<life<<" "<<seed<<" "<<eligible<<" "<<kept<<" "<<active
             <<" "<<strong<<" "<<every<<" "<<unknown<<" "<<labels.size()<<"\n";
    for (const auto& v:labels)
        std::cout<<"C "<<life<<" "<<seed<<" "<<v.target<<" "<<v.number<<" "
                 <<v.heavy<<" "<<v.light<<" "<<v.hit<<" "<<v.period<<"\n";
}
int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    int seed,life;
    U a,b;
    while (std::cin>>seed>>a>>b>>life) {
        assert(a<(U(1)<<36) && b<(U(1)<<36) && life>0 && life<64);
        scan(seed,a,b,life);
    }
    return std::cin.eof()?0:1;
}
