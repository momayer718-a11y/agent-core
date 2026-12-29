// Larger local mirrors. Screen only up to first rewetting, including all negative counts.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>

using U=std::uint64_t;
constexpr int cap=8192;
constexpr int width=16384;
constexpr int limits[]={6,8,10,12,14,16};
constexpr int block=1024;
int edge=0;
inline U mark(int k) {return U(1)<<k;}
struct Site {
    std::array<unsigned char,36> q;
    int a,b;
    int time(int k) const {return q[k];}
    int by(int k) const {return (a/4==k)+2*(b/4==k);}
    U visited() const {return mark(a/4)|mark(b/4);}
};
struct Board {
    int n,id;
    U mask;
    int next[2][144];
    Board(int side,int i,U m):n(side),id(i),mask(m) {
        for(int h=0;h<2;++h) for(int p=0;p<4*n*n;++p) {
            int bit=((mask>>(p/4))&1)^h;
            int x=(p/4)%n,y=p/(4*n),d=(p%4)^(bit?1:3);
            x=(x+(d==0)-(d==2)+n)%n;
            y=(y+(d==1)-(d==3)+n)%n;
            next[h][p]=4*n*y+4*x+d;
        }
    }
    void step(Site& s,int life,int cover=-1,int skip=-1) const {
        int i=s.a/4,j=s.b/4;
        s.a=next[s.time(i)>0 && i!=cover][s.a];
        s.b=next[s.time(j)>0 && j!=cover][s.b];
        for(auto& t:s.q) t-=(t!=0);
        if(i!=skip) s.q[i]=life;
        if(j!=skip) s.q[j]=life;
    }
};
struct Seen {U visit;Site s;int index;};
static Seen table[width];
static U visit=0;
int first(const Site& s,int j) {
    U code=s.a*144+s.b;
    for(int i=0;i<36;i+=4)
        code=code*1177+(s.q[i]+32*s.q[i+1]+1024*s.q[i+2]+32768*s.q[i+3]);
    unsigned k=(code*0x5851F42D4C957F2DULL)>>50;
    while(table[k].visit==visit) {
        const auto& x=table[k].s;
        if(x.a==s.a && x.b==s.b && x.q==s.q) return table[k].index;
        k=(k+1)%width;
    }
    table[k]={visit,s,j};
    return -1;
}
struct Circle {
    std::vector<Site> path;
    int head,n;
    const Site& at(int p) const {return path[head+p];}
    bool walk(const Board& board,int life,Site s) {
        ++visit;path.clear();
        for(int j=0;j<=cap;++j) {
            int k=first(s,j);
            if(k>=0) {head=k;n=j-k;return true;}
            if(j==cap) break;
            path.push_back(s);
            board.step(s,life);
        }
        return false;
    }
};
static Circle base;
static std::vector<Site> route;

int cut(const Board& board,int life,Site s,int src,int dst) {
    ++visit;
    for(int i=0;i<=cap;++i) {
        if(!s.time(dst)) return i;
        if(first(s,i)>=0) return -1;
        if(i<cap) board.step(s,life,src);
    }
    return -2;
}
enum Index { Considered, Continuous, CutUnknown, Eligible, Double, Single, Held, Dry,
             DryUnknown, Never, Wet, Candidates, Aided, Causal, FirstEver, N };
using Counts=std::array<long long,N>;
using Initial=std::array<long long,3>;
void accident(Counts& z,const Board& board,int draw,int life,int i,U absent,U unseen) {
    ++z[Single];
    route.clear();
    Site s=base.at(i);
    route.push_back(s);
    board.step(s,life,-1,edge);
    ++visit;
    int d=-1,w=-1;
    for(int j=0;j<cap;++j) {
        route.push_back(s);
        if(!s.time(edge) && d<0) {d=j;++z[Dry];}
        if(s.time(edge) && d>=0) {w=j;break;}
        if(s.time(edge) && d<0 && s.by(edge)) {++z[Held];return;}
        if(first(s,j)>=0) {
            assert(d>=0);++z[Never];return;
        }
        if(j+1<cap) board.step(s,life);
    }
    if(w<0) {assert(d>=0);++z[DryUnknown];return;}
    ++z[Wet];

    U helpers=0;
    U mask=absent;
    for(;mask;mask&=mask-1) {
        int k=__builtin_ctzll(mask);
        if(!s.time(k) || !route[w].time(k)) continue;
        int start=w;
        while(start>0 && route[start].time(k)) --start;
        if(start<d || route[start].time(k)) continue;
        ++z[Candidates];
        Site v=route[start+1];
        for(int h=start+1;h<=w && !v.time(edge);++h) board.step(v,life,k);
        if(v.time(edge)) continue;
        helpers|=mark(k);
        ++z[Causal];
        if(unseen&mark(k)) ++z[FirstEver];
    }
    if(!helpers) return;
    ++z[Aided];
    std::cout<<"E "<<board.n<<' '<<board.id<<' '<<draw<<' '<<life<<' '<<edge<<' '<<i
             <<' '<<base.head<<' '<<base.n<<' '<<d<<' '<<w<<' '<<helpers<<' '<<(helpers&unseen)<<'\n';
}
void test(Counts& z,const Board& b,int draw,int life,U absent,U unseen) {
    ++z[Considered];
    for(int i=0;i<base.n;++i) if(!base.at(i).time(edge)) return;
    ++z[Continuous];
    for(int i=0;i<base.n;++i) if(base.at(i).by(edge)) {
        int v=cut(b,life,base.at(i),edge,edge);
        if(v<0) {if(v==-2) ++z[CutUnknown];return;}
    }
    ++z[Eligible];
    for(int i=0;i<base.n;++i) {
        int by=base.at(i).by(edge);
        if(by==3) ++z[Double];
        else if(by) accident(z,b,draw,life,i,absent,unseen);
    }
}
void run(Initial& init,Counts* z,const Board& b,int draw,int life,int p) {
    ++init[0];
    int m=4*b.n*b.n;
    if(!base.walk(b,life,{{},p/m,p%m})) {++init[1];return;}
    U absent=mark(b.n*b.n)-1;
    for(int j=0;j<base.n;++j) absent&=~base.at(j).visited();
    if(!absent) {++init[2];return;}
    U unseen=absent;
    for(int j=0;j<base.head;++j) unseen&=~base.path[j].visited();
    for(edge=0;edge<b.n*b.n;++edge) test(z[edge!=0],b,draw,life,absent,unseen);
}
int main() {
    std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
    Counts z[6][2]={};
    Initial init[6]={};
    int n,id,count=0,low=-1;
    U mirror;
    while(std::cin>>n>>id>>mirror) {
        if(low<0) low=id;
        assert(id==low+count && (n==5 || n==6));
        Board b(n,id,mirror);
        for(int j=0;j<2;++j) {
            int poses;
            if(!(std::cin>>poses)) return 2;
            for(int h=0;h<6;++h) run(init[h],z[h],b,j,limits[h],poses);
        }
        if(++count%block==0) {
            for(int h=0;h<6;++h) {
                std::cout<<"I "<<n<<' '<<id+1-block<<' '<<limits[h];
                for(auto v:init[h]) std::cout<<' '<<v;
                std::cout<<'\n';init[h]={};
                for(int k=0;k<2;++k) {
                    std::cout<<"S "<<n<<' '<<id+1-block<<' '<<limits[h]<<' '<<k;
                    for(auto v:z[h][k]) std::cout<<' '<<v;
                    std::cout<<'\n';z[h][k]={};
                }
            }
            std::cout.flush();
        }
    }
    return std::cin.eof() && count%block==0 ? 0 : 1;
}
