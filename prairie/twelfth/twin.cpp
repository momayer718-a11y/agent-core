#include "arrival.hpp"
#include <set>
#include <string>
using namespace arrivals;
using std::cout;
static Track home, twice;
static std::set<std::string> recorded;

void trace(std::string name,const Config& b,int offset,int phase,int status) {
    if (!recorded.insert(name).second) return;
    cout<<"E "<<name<<" "<<b.n<<" "<<b.mask<<" "<<b.d<<" "<<b.c<<" "<<b.h<<" "
        <<home.pre<<" "<<home.size()<<" "<<offset<<" "<<phase<<" "<<status<<" "
        <<twice.pre<<" "<<twice.size()<<"\n";
    // Limit the printed segment, not the observation.
    for(int i=0;i<std::min(96,twice.last);++i){
        const auto& f=twice.f[i];const auto& u=twice.tick[i];
        cout<<"U "<<name<<" "<<i<<" "<<f.jobs<<" "<<f.occupied<<" "<<f.l<<" "
            <<f.r<<" "<<f.pos<<" "<<u.supply<<" "<<u.work<<" "<<u.near<<" "<<u.real<<" "
            <<u.outside<<" "<<u.left<<" "<<u.right<<" "<<u.dl<<" "<<u.dr<<" "
            <<u.ol<<" "<<u.orr<<" "<<twice.f[i+1].pos<<"\n";
    }
}
void solve(const Config& b) {
    int old_cap;
    auto z=initial(b,old_cap);
    assert(old_cap<=b.c);
    bool ok=home.run(b,z,0,b.n,1,[&](int t){return b.cam(t-b.b);},2048);
    assert(ok && home.choice(b)==0);
    const int p=home.size();
    auto index=[&](int t){return home.pre+((t-home.pre)%p+p)%p;};
    int different=0, all=0, sync_different=0, sync_all=0, same_phase=0;
    for(int r=0;r<p;r++){
        bool same=true;
        for(int j=home.pre;j<home.last;j++)
            same &= home.tick[j].work==home.tick[index(j+r)].work;
        auto reference=[&](int t){return home.tick[index(t+r-b.b)].work;};
        int slow=0;
        std::array<int,5> counts{};
        for(int j=home.pre;j<home.last;j++){
            // Confirm from the ordinary cycle that the extra signal cannot get in yet.
            Tick t;
            Frame off=advance(b,home.f[j],t,b.cam(j),reference(j),1);
            assert(off==home.f[j+1]);
            bool closed=twice.run(b,home.f[j].swap(),j,p,1,reference,CUTOFF);
            int status=4;
            if(closed){
                int side=twice.choice(b);
                if(side==0){
                    status=twice.f[twice.pre]==home.f[index(j+twice.pre)] ? 0 : 1;
                    if(!status) {
                        assert(twice.size()==p);
                        slow=std::max(slow,twice.pre);
                    }
                } else status=side==1?2:3;
            }
            if (same){
                assert(status==2 && twice.pre==0);
                for(int i=0;i<p;++i) assert(twice.f[i]==home.f[index(i+j)].swap());
            }
            ++counts[status];
            std::string kind=same?"same":(r%b.n?"offset":"aligned");
            trace(kind+"_"+std::to_string(status),b,r,j-home.pre,status);
        }
        if(!same){
            ++different;
            all+=counts[0]==p;
            if(r%b.n==0){
                ++sync_different;
                sync_all+=counts[0]==p;
            }
        }else ++same_phase;
        cout<<"O "<<b.n<<" "<<b.mask<<" "<<b.d<<" "<<b.c<<" "<<b.h<<" "<<p<<" "
            <<r<<" "<<same;
        for(int x:counts) cout<<" "<<x;
        cout<<" "<<slow<<"\n";
    }
    cout<<"A "<<b.n<<" "<<b.mask<<" "<<b.d<<" "<<b.c<<" "<<b.h<<" "<<home.pre<<" "
        <<p<<" "<<different<<" "<<all<<" "<<sync_different<<" "<<sync_all<<" "<<same_phase<<"\n";
}

int main(){
    int n,w,d,c,h;
    while(std::cin>>n>>w>>d>>c>>h) solve(Config(n,w,d,c,h));
}
