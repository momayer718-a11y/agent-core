#include "arrival.hpp"
#include <map>
using namespace arrivals;
using std::cout;
static Track dual, one, next_track;
using Point=std::array<int,5>;
using Note=std::array<int,15>;
std::map<Point,Note> changed;
std::map<Point,std::array<int,4>> rings;
std::map<std::array<int,4>,std::array<int,25>> two;
std::map<std::array<int,2>,std::array<int,4>> words;
std::array<int,9> extended{};

int old(const Config& b,const Frame& z,std::array<int,25>& a){
    ++a[0];
    if(!dual.run(b,z,0,b.n,2,[&](int i){return b.cam(i-b.b);},2048)) {
        ++a[2];return 3;
    }
    int dest=dual.choice(b);
    ++a[3+dest];
    a[22]=std::max(a[22],dual.pre);
    a[23]=std::max(a[23],dual.size());
    int first=0,switches=0,prev=0,shifts=0,parked=0;
    for(int i=0;i<dual.pre;i++){
        int pos=dual.f[i+1].pos;
        if (pos==b.h || pos==-b.h) {
            if(!first) first=pos;
            if(prev && prev!=pos) ++switches;
            prev=pos;
        }
        parked+=dual.f[i].occupied;
        shifts+=dual.tick[i].supply>dual.tick[i].work;
    }
    bool clear=false,late=false;
    for (int i=dual.pre;i<dual.last;++i){
        auto& e=dual.tick[i]; auto& u=dual.f[i];
        clear |= u.l+u.r==0;
        late |= e.work!=e.supply;
    }
    if(dest==2){
        a[6]+=late; a[7]+=first!=0; a[21]+=!late && !shifts;
    } else {
        assert(!late && prev);
        a[8+dest]+=shifts==1;
        a[10+dest]+=switches>0;
        a[12+dest]+=first!=prev;
        a[14+dest]+=clear;
        a[16+dest]+=clear && shifts==1;
        a[18+dest]+=parked==1;
        a[20]+=b.d>=0 && shifts==1 && dest==0;
        a[24]=std::max(a[24],switches);
    }
    return dest;
}

void fresh(const Config& b,const Frame& z,int prior) {
    auto independent=[&](int i){return b.cam(i-b.b);};
    bool ok=one.run(b,z,0,b.n,1,independent,2048);
    assert(ok);
    int choice=one.choice(b);
    auto& c=changed[{b.n,b.d,b.h,prior,choice}];
    ++c[0];
    bool still=true;
    for(int i=one.pre;i<one.last;++i) still &= one.tick[i].work==one.tick[i].supply;
    c[1]+=still;
    c[2]=std::max(c[2],one.pre);
    c[3]=std::max(c[3],one.size());
    if(choice>=2) return;
    auto& v=rings[{b.n,b.cog(),b.d,b.c,b.h}];
    ++v[choice];
    int hit=0,correct=0,late_hit=0,late_correct=0,unresolved=0;
    for(int j=one.pre;j<one.last;++j) {
        // j is the first delivery that could be altered by the switch at j-b.
        bool done=next_track.run(b,one.f[j].swap(),j,b.n,1,independent,CUTOFF);
        int dest=next_track.choice(b);
        bool match=next_track.mirrored_target(one,j,b.n);
        if(match) assert(dest==choice);
        late_hit+=match;late_correct+=dest==choice;unresolved+=!done;
        ++c[4];
        if(next_track.last>2048 || !done){
            ++c[9];
            cout<<"X "<<b.n<<" "<<b.mask<<" "<<b.d<<" "<<b.c<<" "<<b.h<<" "
                <<choice<<" "<<j-one.pre<<" "<<one.size()<<" "<<next_track.pre<<" "
                <<next_track.size()<<" "<<dest<<" "<<match<<"\n";
            continue;
        }
        correct+=dest==choice;
        if(match){++c[5];++hit;c[10]=std::max(c[10],next_track.pre);}
        else if(dest==choice) ++c[6];
        else if(dest<2) ++c[7];
        else ++c[8];
    }
    int p=one.size();
    c[11]+=hit==p; c[12]+=correct==p;
    c[13]+=correct>0 && correct<p; c[14]+=!correct;
    v[2+choice]+=hit==p;
    extended[choice]+=hit<p && late_hit==p;
    extended[choice+2]+=correct<p && late_correct==p;
    extended[choice+4]+=unresolved>0;
    extended[choice+6]+=unresolved;
    extended[8]+=one.size();
}

template <typename Map> void dump(char tag, const Map& map){
    for(const auto& r:map){
        cout<<tag;
        for(int i:r.first) cout<<" "<<i;
        for(int i:r.second) cout<<" "<<i;
        cout<<"\n";
    }
}

int main(){
    for(int n=3;n<=11;n++) for(int w=1;w<(1<<n);++w) {
        if(!Config(n,w,0,1,1).unique()) continue;
        auto& word=words[{n,w}];
        for(int d=1-n;d<n;++d){
            Config b(n,w,d,1,1);int mincap;
            Frame start=initial(b,mincap);
            for(b.c=1;b.c<=n;b.c++) for(b.h=1;b.h<=3;b.h++){
                auto &a=two[{n,d,b.c,b.h}];
                if(b.c<mincap) {++word[3];continue;}
                int result=old(b,start,a);
                assert(result!=3);
                ++word[result];
                fresh(b,start,result);
            }
        }
    }
    dump('D',two);dump('B',words);dump('T',changed);dump('M',rings);
    cout<<"L";for(auto i:extended) cout<<" "<<i;cout<<"\n";
}
