// Two light carts, two fixed boards, a common row of six expiring films.
// Input: seed, two masks, then eight joint starts. Outputs grouped counts
// and each new recurrent route that followed a dry interval and a novel step.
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
int count(const Pair& w,const Loop& ring,int target) {
    int total=0;
    for(int j=0;j<ring.n;++j) {
        int m=w.coat(ring.at(j),target);
        total+=(m>0)+(m==3);
    }
    return total;
}
enum { Starts, UnresolvedStart, CandidateEdges, UnresolvedEdge, Linked, Double, Solo,
       Held, Dry, UnresolvedFault, Failed, Restored, Novel, Old, Changed,
       Robust, Matched, Some, All, Budget, SameOther, K };
using Tally=std::array<long long,K>;
static Loop base, damaged;
static bool used[2][144];

void trial(Tally& r,const Pair& w,int seed,int draw,int life,int target,int i,int owner) {
    const State orig=base.at(i);
    ++r[Solo];
    if(withstands(w,base,target,i)) {++r[Held]; return;}
    ++r[Dry];
    State s=orig;
    w.step(s,life,-1,owner);
    if(!damaged.build(w,life,s)) {++r[UnresolvedFault]; return;}
    int result=joint(w,life,target,damaged);
    if(result!=1) {++r[result<0?UnresolvedFault:Failed];return;}
    ++r[Restored];
    int dry=-1,wet=-1,last=-1;
    for(int t=0;t<damaged.head;++t) if(!damaged.states[t].q[target]) {
        if(dry<0) dry=t;
        last=t;
    }
    assert(dry>=0);
    for(int t=dry+1;t<=damaged.head;++t) if(damaged.states[t].q[target]) {wet=t;break;}
    assert(wet>dry);
    int newstep=-1;
    for(int t=1;t<=wet;++t) {
        for(int c=0;c<2;++c) {
            int side=damaged.states[t-1].z[c]/4*4 + damaged.states[t].z[c]%4;
            if(!used[c][side]) {newstep=t;break;}
        }
        if(newstep>0) break;
    }
    if(newstep<0) return;
    ++r[Novel];
    if(base.includes(damaged.at(0))) {++r[Old];return;}
    ++r[Changed];
    int gcd=std::gcd(base.n,damaged.n);
    int paired=0, safe=0, same=0, first=-1, first_safe=-1, first_both=-1, weak=0;
    for(int j=0;j<damaged.n;++j) {
        const State& u=damaged.at(j);
        int choice=w.coat(u,target);
        if(!choice || choice==3) continue;
        bool ok=withstands(w,damaged,target,j);
        weak+=!ok;
        if((damaged.head+1+j)%gcd || u.x!=orig.x || u.z[owner]!=orig.z[owner] ||
           choice!=(1<<owner) || u.q[target]!=orig.q[target]) continue;
        if(!paired++) first=j;
        if(ok && !safe++) first_safe=j;
        if(ok && orig.z[1-owner]==u.z[1-owner] && !same++) first_both=j;
    }
    int oldcount=count(w,base,target), newcount=count(w,damaged,target);
    bool budget=(long long)newcount*base.n<=(long long)oldcount*damaged.n;
    r[Robust]+=weak==0;
    r[Matched]+=paired>0;
    r[Some]+=safe>0;
    r[All]+=safe>0 && !weak;
    r[Budget]+=safe>0 && !weak && budget;
    r[SameOther]+=same>0 && !weak && budget;
    std::cout<<"R "<<life<<' '<<seed<<' '<<draw<<' '<<target<<' '<<i<<' '<<owner<<' '
             <<base.head<<' '<<base.n<<' '<<dry<<' '<<wet<<' '<<last+1<<' '<<newstep<<' '
             <<damaged.head+1<<' '<<damaged.n<<' '<<oldcount<<' '<<newcount<<' '
             <<weak<<' '<<paired<<' '<<safe<<' '<<same<<' '<<first<<' '<<first_safe<<' '
             <<first_both<<' '<<budget<<'\n';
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
        for(auto& z:used) std::fill(z,z+144,false);
        for(int j=0;j<base.n;++j) for(int c=0;c<2;++c)
            used[c][base.at(j).z[c]/4*4+w.moves(base.at(j),c).z%4]=true;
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
