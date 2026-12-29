#include "bench.hpp"
#include <string>
using namespace bench;
using std::cout;
using Group=std::array<int,4>;
using Site=std::array<int,5>;
using Counts=std::array<long long,25>;
static Track t, twin;
static std::map<Group,Counts> stats;
static std::map<std::string,Site> examples;

void emit(const Bench& b, const std::string& label) {
    for(int j=0;j<t.end;++j){
        S s=t.s[j]; auto e=t.e[j];
        cout<<"R "<<label<<" "<<b.n<<" "<<b.word<<" "<<b.d<<" "<<b.c<<" "<<b.h<<" "
            <<t.first<<" "<<t.end-t.first<<" "<<j<<" "<<s.phase<<" "<<s.backlog<<" "
            <<s.wait<<" "<<s.belt<<" "<<s.l<<" "<<s.r<<" "<<s.gate<<" "<<e.x<<" "
            <<e.hit<<" "<<e.near<<" "<<e.far<<" "<<e.twin<<" "<<e.inL<<" "<<e.inR<<" "
            <<e.outL<<" "<<e.outR<<" "<<e.spillL<<" "<<e.spillR<<" "<<t.s[j+1].gate<<"\n";
    }
}

void evaluate(const Bench& b, const S& start, Counts& a, std::vector<int>& v){
    ++a[0];
    if(!t.run(b,start)){++a[2];return;}
    int shift=0, repay=0, occupied=0, first=0, prev=0, changes=0, late=0;
    for(int j=0;j<t.first;++j) {
        auto e=t.e[j];
        shift+=e.x>e.hit;
        repay+=e.x<e.hit;
        occupied+=t.s[j].wait;
        if (std::abs(t.s[j+1].gate)==b.h) {
            int k=t.s[j+1].gate;
            if(!first) first=k;
            changes+=prev && k!=prev;
            prev=k;
        }
    }
    bool normal=true, quiet=true, empty=false;
    int left=0,right=0, g=t.s[t.first].gate;
    for (int j=t.first;j<t.end;++j) {
        const auto& s=t.s[j]; auto e=t.e[j];
        normal=normal && !s.backlog && !s.wait && e.x==e.hit && e.far==e.twin;
        quiet=quiet && s.gate==g;
        left+=e.outL; right+=e.outR;
        empty=empty || (s.l==0 && s.r==0);
        late+=e.x!=e.hit;
    }
    a[22]=std::max(a[22],(long long)t.first);
    a[23]=std::max(a[23],(long long)(t.end-t.first));
    if (!(normal && quiet && std::abs(g)==b.h && (left+right)*b.n==(t.end-t.first)*b.weight
        && (g<0 ? right==0 : left==0))) {
        ++a[5]; ++v[2];
        a[6]+=late>0;
        a[7]+=first!=0;
        if (!late && !shift) ++a[21];
        return;
    }
    int side=(g>0); // zero means the actual follower was kept
    assert(shift==repay && shift>=1 && t.end-t.first==b.n && prev==g);
    ++a[3+side]; ++v[side];
    a[8+side]+=shift==1;
    a[10+side]+=changes>0;
    a[12+side]+=first==-g;
    a[14+side]+=empty;
    a[16+side]+=shift==1 && empty;
    a[18+side]+=occupied==1;
    a[20]+=b.d>=0 && shift==1 && side==0;
    a[24]=std::max(a[24],(long long)changes);
    // Reversal of origin, cart removed, and both common sources.
    bool done=twin.run(b,start,2);
    assert(done && twin.end==t.end && twin.first==t.first);
    for(int j=0;j<t.end;++j) assert(t.s[j].mirror()==twin.s[j]);
    Event e{};
    for(int j=t.first;j<t.end;++j){
        S s=t.s[j];
        // Change wiring after the press is quiet. A cycle with equal rods stays a cycle.
        assert(b.step(s,e,2)==t.s[j+1]);
        if(s.l==s.r){
            s.gate*=-1;
            assert(s==t.s[j].mirror());
            assert(b.step(s,e,1)==t.s[j+1].mirror());
        }
    }
    done=twin.run(b,start,1,false);
    assert(done && twin.first==0 && twin.end==b.n);
    for(int j=0;j<twin.end;++j) assert(twin.s[j].gate==0 && twin.e[j].x==twin.e[j].hit);
    for (int common: {0,3}) {
        bool closed=twin.run(b,start,common);
        for(int j=0;j<twin.end;++j) assert(twin.s[j].mirror()==twin.s[j]);
        // The symmetry holds at each step even when a control hits the horizon.
        if (!closed) ++a[1];
    }
    std::string sign=side?"independent":"follower";
    Site w={b.n,b.word,b.d,b.c,b.h};
    examples.emplace(sign,w);
    if(shift==1 && empty) examples.emplace(sign+"_one",w);
    if(changes) examples.emplace(sign+"_turn",w);
    if(first==-g) examples.emplace(sign+"_reverse",w);
    if(b.d>=0 && shift>1) examples.emplace(sign+"_late",w);
    if(first==-g && empty && b.d>=0) examples.emplace(sign+"_return",w);
}

int main(){
    for(int n=3;n<=11;n++){
        for(int w=1;w<(1<<n);w++){
            Bench warm(n,w,0,1,1);
            if(warm.weight*2>=n || !warm.primitive()) continue;
            std::vector<int> v(4);
            for(int d=1-n; d<n; d++){
                Bench b(n,w,d,1,1); S initial;
                int low=b.initial(initial);
                for(b.c=1;b.c<=n;b.c++){
                    for(b.h=1;b.h<=3;b.h++){
                        auto& a=stats[{n,d,b.c,b.h}];
                        if (b.c<low) {++v[3];continue;}
                        evaluate(b,initial,a,v);
                    }
                }
            }
            cout<<"W "<<n<<" "<<w;
            for(int total:v) cout<<" "<<total;
            cout<<"\n";
        }
    }
    for (const auto& pair:stats) {
        cout<<"T";
        for(int k:pair.first) cout<<" "<<k;
        for(auto k:pair.second) cout<<" "<<k;
        cout<<"\n";
    }
    for (const auto& pair:examples) {
        const auto& w=pair.second;
        Bench b(w[0],w[1],w[2],w[3],w[4]); S initial;
        b.initial(initial);
        bool ok=t.run(b,initial); assert(ok);
        emit(b,pair.first);
    }
}
