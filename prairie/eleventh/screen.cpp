// Fixed-board dynamics from stage ten. No selection on anything after first wetting.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <numeric>
#include <vector>

using U = std::uint64_t;
constexpr int limit=32768, width=65536, block=1024;
struct State {
    int x, z[2], q[6];
    bool hit(int car) const { return q[x]>0 && z[car]/4==(x+3)%6; }
    bool uses(int target) const { return x==target && (hit(0)||hit(1)); }
    U key() const {
        U k=(x*144+z[0])*144+z[1];
        for(int v:q) k=k*64+v;
        return k;
    }
};
struct Mark { U gen, id; int at; };
static Mark seen[width];
static U now=0;
int previous(U key,int t) {
    unsigned pos=(key*11400714819323198485ULL)>>48;
    while(seen[pos].gen==now && seen[pos].id!=key) pos=(pos+1)&(width-1);
    if(seen[pos].gen==now) return seen[pos].at;
    seen[pos]={now,key,t};
    return -1;
}
struct Move { int z, edge; };
struct Pair {
    U a,b;
    Move route[2][2][144];
    Pair(U left, U right):a(left),b(right) {
        for(int car=0;car<2;++car) for(int bit=0;bit<2;++bit) for(int p=0;p<144;++p) {
            int row=p/24, col=(p/4)%6;
            const int mirror=(((car?b:a)>>(p/4))&1)^bit;
            int d=(p%4)^(mirror?1:3);
            int r=(row+(d==1)-(d==3)+6)%6, c=(col+(d==0)-(d==2)+6)%6;
            route[car][bit][p]={24*r+4*c+d,row||r?-1:(d==0?col:c)};
        }
    }
    Move moves(const State& s,int car,int mute=-1) const {
        return route[car][s.x!=mute && s.hit(car)][s.z[car]];
    }
    int coat(const State& s,int edge) const {
        return (moves(s,0).edge==edge)+2*(moves(s,1).edge==edge);
    }
    void step(State& s,int life,int mute=-1,int omit=-1) const {
        auto i=moves(s,0,mute), j=moves(s,1,mute);
        s.z[0]=i.z; s.z[1]=j.z;
        s.x=(s.x+1)%6;
        for(int& q:s.q) q-=q!=0;
        if(i.edge>=0 && omit!=0) s.q[i.edge]=life;
        if(j.edge>=0 && omit!=1) s.q[j.edge]=life;
    }
};
struct Loop {
    std::vector<State> states;
    int head=0, n=0;
    const State& at(int j) const {return states[head+j];}
    bool build(const Pair& w,int life,State s) {
        states.clear(); ++now;
        for (int t=0;t<=limit;++t) {
            int i=previous(s.key(),t);
            if(i>=0) {
                head=i; n=t-i;
                assert(n%6==0 && n>0);
                return true;
            }
            if(t==limit) break;
            states.push_back(s);
            w.step(s,life);
        }
        return false;
    }
    bool includes(const State& s) const {
        U id=s.key();
        for(int i=0;i<n;++i) if(at(i).key()==id) return true;
        return false;
    }
};
// Is continuous operation lost if this edge can no longer steer either cart?
int goes_dry(const Pair& w,int life,int target,State s) {
    ++now;
    for(int t=0;t<=limit;++t) {
        if(!s.q[target]) return 1;
        if(previous(s.key(),t)>=0) return 0;
        if(t<limit) w.step(s,life,target);
    }
    return -1;
}
int joint(const Pair& w,int life,int target,const Loop& ring) {
    bool active=false;
    for(int j=0;j<ring.n;++j) {
        if(!ring.at(j).q[target]) return 0;
        active|=ring.at(j).uses(target);
    }
    if(!active) return 0;
    for(int i=0;i<ring.n;++i) if(ring.at(i).uses(target)) {
        int r=goes_dry(w,life,target,ring.at(i));
        if(r!=1) return r;
    }
    return 1;
}
// If there is a later deposit before expiry, the two trajectories match at it.
bool withstands(const Pair& w,const Loop& ring,int target,int j) {
    for(int k=1;k<ring.at(j).q[target];++k)
        if(w.coat(ring.at((j+k)%ring.n),target)) return true;
    return false;
}

enum Count { Starts, UnresolvedStart, CandidateEdges, UnresolvedEdge, Linked, Double,
             Solo, Held, Dry, UnknownWet, StillDry, Wet, Side, Spells, Events, Helpers, Fresh, K };
using Tally=std::array<long long,K>;
static Loop base;
static std::vector<State> path;

void trial(Tally& r,const Pair& w,int seed,int draw,int life,int target,int i,int owner) {
    ++r[Solo];
    if(withstands(w,base,target,i)) {++r[Held];return;}
    ++r[Dry];
    State s=base.at(i);
    path.clear();
    path.push_back(s);
    w.step(s,life,-1,owner);
    int d=-1,wet=-1;
    ++now;
    for(int j=0;j<limit;++j) {
        path.push_back(s);
        if(!s.q[target] && d<0) d=j;
        if(s.q[target] && d>=0) {wet=j;break;}
        if(previous(s.key(),j)>=0) {assert(d>=0);++r[StillDry];return;}
        w.step(s,life);
    }
    if(wet<0) {++r[UnknownWet];return;}
    ++r[Wet];
    int spells=0, essential=0, fresh=0;
    for(int b=0;b<6;++b) {
        if(b==target || !s.q[b] || !path[wet].q[b]) continue;
        int j=wet;
        while(j>0 && path[j].q[b]) --j;
        if(j<d || path[j].q[b]) continue;
        ++r[Spells];spells|=1<<b;
        State off=path[j+1];
        for(int k=j+1;k<=wet && !off.q[target];++k)
            w.step(off,life,b);
        if(off.q[target]) continue;
        ++r[Helpers];essential|=1<<b;
        bool absent=true;
        for(int g=0;g<base.n;++g) if(base.at(g).q[b]) {absent=false;break;}
        if(absent) {++r[Fresh];fresh|=1<<b;}
    }
    if(!spells) return;
    ++r[Side];
    if(!essential) return;
    ++r[Events];
    std::cout<<"E "<<seed<<' '<<draw<<' '<<life<<' '<<target<<' '<<i<<' '<<owner
             <<' '<<base.head<<' '<<base.n<<' '<<d<<' '<<wet<<' '<<spells<<' '<<essential
             <<' '<<fresh<<'\n';
}
void run(Tally& r,const Pair& w,int seed,int draw,int life,int poses) {
    State s={0,{poses/144,poses%144},{}};
    ++r[Starts];
    if(!base.build(w,life,s)) {++r[UnresolvedStart]; return;}
    for(int t=0;t<6;++t) {
        bool wet=true, touched=false;
        for(int j=0;j<base.n;++j) {
            if(!base.at(j).q[t]) {wet=false;break;}
            touched|=base.at(j).uses(t);
        }
        if(!wet || !touched) continue;
        ++r[CandidateEdges];
        int ok=joint(w,life,t,base);
        if(ok<0) {++r[UnresolvedEdge];continue;}
        if(!ok) continue;
        ++r[Linked];
        for(int j=0;j<base.n;++j) {
            int m=w.coat(base.at(j),t);
            if(m==3) {++r[Double];continue;}
            if(m) trial(r,w,seed,draw,life,t,j,m-1);
        }
    }
}
int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    constexpr int lives[]={16,20,24,28,32};
    Tally totals[5]={};
    int seed, index=0, start=0;
    U a,b;
    while(std::cin>>seed>>a>>b) {
        if(index%block==0) start=seed;
        assert(seed==start+index%block && a<(1ULL<<36) && b<(1ULL<<36));
        Pair w(a,b);
        for(int i=0;i<8;++i) {
            int poses;
            if(!(std::cin>>poses)) return 2;
            for(int k=0;k<5;++k) run(totals[k],w,seed,i,lives[k],poses);
        }
        if(++index%block==0) {
            for(int k=0;k<5;++k) {
                std::cout<<"C "<<lives[k]<<' '<<start;
                for(auto n:totals[k]) std::cout<<' '<<n;
                std::cout<<'\n';
                totals[k]={};
            }
            std::cout.flush();
        }
    }
    return std::cin.eof() && index%block==0?0:1;
}
