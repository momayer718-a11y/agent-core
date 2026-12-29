// Same boards and local motion as sweep.cpp. Only the length of the missed contacts changes.
#define main single_miss_main
#include "sweep.cpp"
#undef main

constexpr int ks[]={2,3,4,8};
enum Field { Cases, NoContact, PendingBefore, PendingAfter, Recovered, NewSpells, ReadSpells,
             WithAid, Needed, FirstTime, AfterLast, BothChecks, NF };
using Stat=std::array<long long,NF>;
using Stack=std::array<Stat,4>;
#include "pressure.cpp"

void score(Stat& a,const Board& b,int draw,int life,int i,U absent,U unseen,
           int d,int w,int k,const int* times) {
    ++a[Recovered];
    Site s=route[w];
    assert(s.by(edge) && !s.time(edge));
    b.step(s,life);
    U works=0, late=0;
    for(U mask=absent; mask; mask&=mask-1) {
        int y=__builtin_ctzll(mask);
        if(!s.time(y) || !route[w].time(y)) continue;
        int j=w;
        while(j>0 && route[j].time(y)) --j;
        if(j<d || route[j].time(y)) continue;
        ++a[NewSpells];
        int f=j+1;
        while(f<=w && !route[f].by(y)) ++f;
        if(f>w) continue;
        ++a[ReadSpells];
        Site v=route[f];
        int count=0;
        while(count<k && times[count]<f) ++count;
        bool hit=false;
        for(int g=f;g<=w;++g) {
            if(v.by(edge) && ++count>k) {hit=true;break;}
            b.step(v,life,y,edge);
        }
        if(hit) continue;
        ++a[Needed];works|=mark(y);
        if(unseen&mark(y)) ++a[FirstTime];
        if(f>times[k-1]) {
            ++a[AfterLast];late|=mark(y);
            if(unseen&mark(y)) ++a[BothChecks];
        }
    }
    if(!works) return;
    ++a[WithAid];
    follow::result(b,draw,life,i,d,w,k,times,works,unseen,late);
}

void series(Stack& z,const Board& b,int draw,int life,int i,U absent,U unseen) {
    Site s=base.at(i);
    int d=s.time(edge)-1;
    // Up to and including the first return to the tile, both runs have the same poses.
    for(int j=1;j<=d;++j) if(base.at((i+j)%base.n).by(edge)) return;
    for(auto& a:z) ++a[Cases];
    route.clear();
    int times[8]={};
    int count=0,r=0;
    bool never=false;
    ++visit;
    for(int t=0;t<cap;++t) {
        route.push_back(s);
        if(s.by(edge)) {
            if(count>0) assert(t>d && !s.time(edge));
            if(count==ks[r]) {
                score(z[r],b,draw,life,i,absent,unseen,d,t,count,times);
                if(++r==4) return;
            }
            times[count++]=t;
            ++visit; // repeated states are comparable only while the skipped count is fixed
        }
        if(first(s,t)>=0) {never=true;break;}
        b.step(s,life,-1,edge);
    }
    for(;r<4;++r)
        ++z[r][never ? NoContact : count<ks[r] ? PendingBefore : PendingAfter];
}

void cohort(Stack* z,const Board& b,int draw,int life,int p) {
    int m=4*b.n*b.n;
    if(!base.walk(b,life,{{},p/m,p%m})) return;
    U absent=mark(b.n*b.n)-1;
    for(int j=0;j<base.n;++j) absent&=~base.at(j).visited();
    if(!absent) return;
    U unseen=absent;
    for(int j=0;j<base.head;++j) unseen&=~base.path[j].visited();
    for(edge=0;edge<b.n*b.n;++edge) {
        bool eligible=true;
        for(int i=0;i<base.n;++i) if(!base.at(i).time(edge)) {eligible=false;break;}
        if(!eligible) continue;
        for(int i=0;i<base.n;++i) if(base.at(i).by(edge)) {
            if(cut(b,life,base.at(i),edge,edge)<0) {eligible=false;break;}
        }
        if(!eligible) continue;
        for(int i=0;i<base.n;++i) {
            int q=base.at(i).by(edge);
            if(q==1 || q==2) series(z[edge!=0],b,draw,life,i,absent,unseen);
        }
    }
}
int main() {
    std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
    Stack z[6][2]={};
    int n,id,count=0,low=-1;
    U mirror;
    while(std::cin>>n>>id>>mirror) {
        if(low<0) low=id;
        assert(id==low+count && (n==5 || n==6));
        Board b(n,id,mirror);
        for(int j=0;j<2;++j) {
            int poses;
            if(!(std::cin>>poses)) return 2;
            for(int h=0;h<6;++h) cohort(z[h],b,j,limits[h],poses);
        }
        if(++count%block==0) {
            for(int h=0;h<6;++h) for(int k=0;k<2;++k) for(int r=0;r<4;++r) {
                std::cout<<"T "<<n<<' '<<id+1-block<<' '<<limits[h]<<' '<<k<<' '<<ks[r];
                for(auto v:z[h][k][r]) std::cout<<' '<<v;
                std::cout<<'\n';z[h][k][r]={};
            }
            follow::flush(n,id+1-block);
            std::cout.flush();
        }
    }
    return std::cin.eof() && count%block==0 ? 0 : 1;
}
