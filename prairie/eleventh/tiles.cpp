// Local experiment. Every step has exactly two attempts to paint the departing tiles.
// The state includes both poses and every site's remaining lifetime. Exact comparisons.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>

using U=std::uint64_t;
constexpr int cap=4096;
constexpr int cells=16;
constexpr int width=8192;
constexpr int edge=0;
constexpr int limits[]={4,6,8,10,12};
constexpr int block=1024;
struct Site {
    U q;
    int a,b;
    int time(int k) const {return (q>>(4*k))&15;}
    int by(int k) const {return (a/4==k)+2*(b/4==k);}
    void paint(int k,int life) {q=(q&~(U(15)<<(4*k)))|(U(life)<<(4*k));}
};
struct Board {
    int next[2][64];
    int mask;
    explicit Board(int m):mask(m) {
        for(int h=0;h<2;++h) for(int p=0;p<64;++p) {
            int bit=((mask>>(p/4))&1)^h;
            int x=(p/4)%4,y=p/16,d=(p%4)^(bit?1:3);
            x=(x+(d==0)-(d==2)+4)%4;
            y=(y+(d==1)-(d==3)+4)%4;
            next[h][p]=16*y+4*x+d;
        }
    }
    void step(Site& s,int life,int cover=-1,int skip=-1) const {
        int i=s.a/4,j=s.b/4;
        s.a=next[s.time(i)>0 && i!=cover][s.a];
        s.b=next[s.time(j)>0 && j!=cover][s.b];
        U t=s.q|(s.q>>2);
        s.q-=(t|(t>>1))&0x1111111111111111ULL;
        if(i!=skip) s.paint(i,life);
        if(j!=skip) s.paint(j,life);
    }
};
struct Seen {U visit,q;int poses,index;};
static Seen table[width];
static U visit=0;
int first(Site s,int j) {
    int p=s.a*64+s.b;
    U hash=s.q+U(p)*0x9E3779B97F4A7C15ULL;
    unsigned k=(hash*0x5851F42D4C957F2DULL)>>51;
    while(table[k].visit==visit) {
        if(table[k].q==s.q && table[k].poses==p) return table[k].index;
        k=(k+1)%width;
    }
    table[k]={visit,s.q,p,j};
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
enum Index { Starts, Censored, Continuous, CutUnknown, Eligible, Double, Single, Held,
             Dry, DryUnknown, Never, Wet, Candidates, Causal, Aided, Absent, Opposite, N };
using Counts=std::array<long long,N>;
void accident(Counts& z,const Board& board,int draw,int life,int i,int absent) {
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
    int helpers=0;
    for(int k=0;k<cells;++k) {
        if(k==edge || !s.time(k) || !route[w].time(k)) continue;
        int start=w;
        while(start>0 && route[start].time(k)) --start;
        if(start<d || route[start].time(k)) continue;
        ++z[Candidates];
        Site v=route[start+1];
        for(int h=start+1;h<=w && !v.time(edge);++h) board.step(v,life,k);
        if(v.time(edge)) continue;
        helpers|=1<<k;
        ++z[Causal];
        if(absent&(1<<k)) {
            ++z[Absent];
            if(k==10) ++z[Opposite];
        }
    }
    if(!helpers) return;
    ++z[Aided];
    std::cout<<"E "<<board.mask<<' '<<draw<<' '<<life<<' '<<i<<' '<<base.head<<' '<<base.n
             <<' '<<d<<' '<<w<<' '<<helpers<<' '<<(helpers&absent)<<'\n';
}
void run(Counts& z,const Board& board,int j,int life,int p) {
    ++z[Starts];
    if(!base.walk(board,life,{0,p/64,p%64})) {++z[Censored];return;}
    int absent=(1<<cells)-1;
    for(int i=0;i<base.n;++i) {
        Site s=base.at(i);
        if(!s.time(edge)) return;
        absent&=~((1<<(s.a/4))|(1<<(s.b/4)));
    }
    ++z[Continuous];
    for(int i=0;i<base.n;++i) if(base.at(i).by(edge)) {
        int v=cut(board,life,base.at(i),edge,edge);
        if(v<0) {if(v==-2) ++z[CutUnknown];return;}
    }
    ++z[Eligible];
    for(int i=0;i<base.n;++i) {
        int by=base.at(i).by(edge);
        if(by==3) ++z[Double];
        else if(by) accident(z,board,j,life,i,absent);
    }
}
int main() {
    std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
    Counts z[5]={};
    int n,firstBoard=-1,count=0;
    while(std::cin>>n) {
        if(firstBoard<0) firstBoard=n;
        assert(n==firstBoard+count);
        Board b(n);
        for(int j=0;j<2;++j) {
            int poses;
            if(!(std::cin>>poses)) return 2;
            for(int h=0;h<5;++h) run(z[h],b,j,limits[h],poses);
        }
        if(++count%block==0) {
            for(int h=0;h<5;++h) {
                std::cout<<"S "<<n+1-block<<' '<<limits[h];
                for(auto v:z[h]) std::cout<<' '<<v;
                std::cout<<'\n';z[h]={};
            }
        }
    }
    return std::cin.eof() && count%block==0 ? 0 : 1;
}
