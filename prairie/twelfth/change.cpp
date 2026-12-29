#include "history.hpp"
#include <string>
using namespace bench;
using std::cout;

static Path base,live,after,control;
using Point=std::array<int,5>;
using Count=std::array<int,15>;
using Member=std::array<int,4>;
static std::map<Point,Count> by_group;
static std::map<Point,Member> by_ring;
static std::map<std::string,Point> first;
static std::array<long long,6> checks{};

void describe(std::string id, int branch, const Path& v) {
    for(int j=0;j<v.end;++j){
        S s=v.s[j]; auto e=v.e[j];
        cout<<"R "<<id<<" "<<branch<<" "<<v.first<<" "<<v.end-v.first<<" "<<j<<" "<<s.phase<<" "<<s.backlog<<" "
            <<s.wait<<" "<<s.belt<<" "<<s.l<<" "<<s.r<<" "<<s.gate<<" "<<e.x<<" "
            <<e.hit<<" "<<e.near<<" "<<e.far<<" "<<e.twin<<" "<<e.inL<<" "<<e.inR<<" "
            <<e.outL<<" "<<e.outR<<" "<<e.spillL<<" "<<e.spillR<<" "<<v.s[j+1].gate<<"\n";
    }
}

void example(std::string label, Point w) {
    Bench b(w[0],w[1],w[2],w[3],w[4]);
    S z; b.initial(z);
    auto step=[&](S v,Event& e){return loaded(b,v,e);};
    bool ok=live.follow(z,step);
    assert(ok);
    cout<<"E "<<label;
    for(int x:w) cout<<" "<<x;
    cout<<" "<<live.first<<" "<<live.end-live.first<<" "<<live.code(b)<<"\n";
    describe(label,-1,live);
    if(live.code(b)<2) for(int j=live.first;j<live.end;++j){
        auto reversed = live.s[j].mirror();
        after.follow(reversed,step);
        cout<<"P "<<label<<" "<<j-live.first<<" "<<after.first<<" "<<after.end-after.first
            <<" "<<after.code(b)<<" "<<after.epoch(live)<<"\n";
        if(j==live.first) describe(label,0,after);
    }
}

void evaluate(const Bench& b,S start) {
    Point w{b.n,b.word,b.d,b.c,b.h};
    auto step=[&](S v,Event& e){return loaded(b,v,e);};
    base.run(b,start);
    int old=base.code(b);
    if(old<2) assert(base.old_clock());
    live.follow(start,step);
    int cur=live.code(b);
    auto &c=by_group[{b.n,b.d,b.h,old,cur}];
    ++c[0];
    c[1]+=live.old_clock();
    c[2]=std::max(c[2],live.first);
    c[3]=std::max(c[3],live.end-live.first);
    // These controls share the same initial phase and loads.
    for(int wiring: {0,3}){
        bool ok=control.follow(start,[&](S v,Event& e){return loaded(b,v,e,wiring);});
        ++checks[wiring==0?0:1]; if(!ok) ++checks[2];
        for(int i=0;i<control.end;++i) assert(control.s[i].mirror()==control.s[i]);
    }
    bool done=control.run(b,start,1,false);
    assert(done && control.first==0 && control.end==b.n);
    ++checks[3];
    if(cur>=2) return;
    Member &m=by_ring[{b.n,rep(b.n,b.word),b.d,b.c,b.h}];
    ++m[cur];
    std::string label=cur==0?"follower":"independent";
    first.emplace(label,w);
    int phases=live.end-live.first, same=0, target=0;
    for(int j=live.first;j<live.end;++j) {
        // Upstream rewiring at phase j-b. At j the first affected deliveries can arrive.
        S u=live.s[j].mirror();
        after.follow(u,step);
        ++c[4];
        int dest=after.code(b), k=after.epoch(live);
        if(k>=0){
            assert(dest==cur);
            ++c[5];++same;
            c[10]=std::max(c[10],k);
        } else if(dest==cur) ++c[6];
        else if(dest<2) ++c[7];
        else if(dest==2) ++c[8];
        else ++c[9];
        target+=dest==cur;
    }
    c[11]+=same==phases;
    c[12]+=target==phases;
    c[13]+=0<target && target<phases;
    c[14]+=target==0;
    if(0<target && target<phases) first.emplace(label+"_part",w);
    if(same==phases){
        ++m[2+cur];
        first.emplace(label+"_strict",w);
        if(b.d>=0) first.emplace(label+"_late",w);
        if(b.h>1) first.emplace(label+"_long",w);
        // A recorded movement offered at both rods from the start cannot break symmetry.
        // Replay the observed driven signals of the unaltered run, not the current press.
        S q=start;
        for(int i=0;i<live.end;++i){
            auto f=live.e[i];
            int x=b.x(q.phase), hit=!q.wait && q.backlog+x>0;
            int near=(q.belt>>(b.a-1))&1;
            int l=q.l+(q.gate<b.h ? f.far : 0);
            int r=q.r+(q.gate>-b.h ? f.far : 0);
            int useL=near && l>0, useR=near && r>0;
            l-=useL; r-=useR;
            q.gate=std::clamp(q.gate+(l>b.c)-(r>b.c),-b.h,b.h);
            q.l=std::min(b.c,l); q.r=std::min(b.c,r);
            q.wait=useL||useR;
            q.belt=(q.belt*2+hit)&b.bits;
            q.backlog+=x-hit; q.phase=(q.phase+1)%b.n;
            assert(q.mirror()==q);
        }
        ++checks[4+cur];
    }
}

int main(){
    for(int n=3;n<=11;++n){
        for(int word=1;word<(1<<n);++word){
            Bench warm(n,word,0,1,1);
            if (warm.weight*2>=n || !warm.primitive()) continue;
            for(int d=1-n;d<n;++d){
                Bench b(n,word,d,1,1); S z;
                int low=b.initial(z);
                for(b.c=std::max(1,low);b.c<=n;++b.c)
                    for(b.h=1;b.h<=3;++b.h) evaluate(b,z);
            }
        }
    }
    for(auto& q: by_group){
        cout<<"G";
        for(auto v:q.first) cout<<" "<<v;
        for(auto v:q.second) cout<<" "<<v;
        cout<<"\n";
    }
    for(auto& q: by_ring) {
        cout<<"M";
        for(auto v:q.first) cout<<" "<<v;
        for(auto v:q.second) cout<<" "<<v;
        cout<<"\n";
        for(int j=0;j<2;++j) if(q.second[2+j]==q.first[0])
            first.emplace(j==0?"follower_ring":"independent_ring",q.first);
    }
    for(const auto& it:first) example(it.first,it.second);
    cout<<"C";
    for (auto x:checks) cout<<" "<<x;
    cout<<"\n";
}
