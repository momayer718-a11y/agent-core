// Included from delay.cpp. Check both copies, the first-read block, and a displaced omission.
// A known dry tick remains known if an unrelated later cycle is censored.
namespace follow {
enum Metric { Total, Chance, Saved, Lost, Both, Longer, Sooner, Tied, Unclear,
              Joint, UnknownCut, R1, R2, R3, R4, R5, Fails, Fades, OtherAlive, LostTest,
              R1Sources, R2Sources, R3Sources, R4Sources, R5Sources, WinSources, LossSources, Count };
using J=long long;
struct Stats {
    std::array<J,Count> cnt{};
    std::array<int,7> recent{};
    void source(int i,int id) {
        if(recent[i]!=id+1) {recent[i]=id+1;++cnt[R1Sources+i];}
    }
};
static Stats totals[5][2];
static bool printed[4][7];
struct After {
    std::array<int,36> dry;
    std::vector<Site> states;
    int head,n;
    void track(const Board& b,int life,Site s,U watch,bool end_early) {
        head=n=0;
        dry.fill(-2);
        states.clear();
        ++visit;
        for(int j=0;j<=cap;++j) {
            if(!s.time(edge) && dry[edge]==-2) dry[edge]=j;
            for(U m=watch;m;m&=m-1) {
                int y=__builtin_ctzll(m);
                if(!s.time(y)) {dry[y]=j;watch&=~mark(y);}
            }
            if(!watch && end_early) return;
            int t=first(s,j);
            if(t>=0) {
                head=t;n=j-head;
                for(int& q:dry) if(q==-2) q=-1;
                return;
            }
            if(j==cap) break;
            states.push_back(s);
            b.step(s,life);
        }
    }
    int depends(const Board& b,int life,int src,int target) const {
        assert(n);
        bool any=false,uncertain=false;
        for(int j=head;j<head+n;++j) if(states[j].by(src)) {
            any=true;
            int v=cut(b,life,states[j],src,target);
            if(v==-1) return 0;
            if(v==-2) uncertain=true;
        }
        return uncertain ? -2 : int(any);
    }
    // -2 unknown, 0 always dry, 1 intermittent, 2 always wet in the eventual orbit.
    int later(int y) const {
        if(!n) return -2;
        int v=0;
        for(int j=head;j<head+n;++j) v+=states[j].time(y)>0;
        return v==n?2:(v?1:0);
    }
};
static After keep,miss,other;

void result(const Board& b,int draw,int life,int i,int d,int w,int k,const int* times,
            U helpers,U unseen,U late) {
    int index=0;
    while(ks[index]!=k) ++index;
    Site start=route[w], yes=start, no=start;
    int by=start.by(edge);
    int aside=by==3?-1:by==1?start.b/4:start.a/4;
    b.step(yes,life);
    b.step(no,life,-1,edge);
    int gap=-1, reader=0;
    Site u=yes, v=no;
    for(int j=1;j<=life;++j) {
        assert(u.a==v.a && u.b==v.b);
        if(u.by(edge)) {
            gap=j;reader=u.by(edge);
            Site hidden=u;
            b.step(hidden,life,edge);
            b.step(u,life);
            b.step(v,life);
            // At divergence all site stocks agree. Blocking the read copies the miss exactly.
            assert(u.q==v.q && (u.a!=v.a || u.b!=v.b));
            assert(hidden.q==v.q && hidden.a==v.a && hidden.b==v.b);
            break;
        }
        b.step(u,life);b.step(v,life);
    }
    if(gap<0) assert(u.q==v.q && u.a==v.a && u.b==v.b);
    keep.track(b,life,yes,helpers,true);
    if(gap>0) miss.track(b,life,no,helpers,!keep.n);
    bool tried=false;
    for(U bits=helpers;bits;bits&=bits-1) {
        int y=__builtin_ctzll(bits);
        int ya=keep.dry[edge], yr=keep.dry[y], nr=gap>0?miss.dry[y]:yr;
        int flag=Unclear;
        if(yr!=-2 && nr!=-2) {
            if(yr<0) flag=nr<0?Both:Saved;
            else if(nr<0) flag=Lost;
            else flag=yr>nr?Longer:yr<nr?Sooner:Tied;
        }
        int ab=-1,ba=-1,ca=-3,cb=-3,fa=-3,fb=-3,level=0;
        bool is_new=(unseen&mark(y))!=0;
        bool last=(late&mark(y))!=0;
        if(flag==Saved) {
            assert(gap>0 && keep.n);
            fa=miss.later(edge);fb=miss.later(y);
            if(ya==-1) {
                ab=keep.depends(b,life,edge,y);
                ba=keep.depends(b,life,y,edge);
                if(ab==1 && ba==1) {
                    level=1;
                    if(aside>=0) {
                        if(!tried) {
                            Site r=start;
                            b.step(r,life,-1,aside);
                            other.track(b,life,r,helpers,false);
                            tried=true;
                        }
                        ca=other.dry[edge];cb=other.dry[y];
                        if(cb==-1 && ca==-1) {
                            level=2;
                            if(reader==3-by) {
                                level=3;
                                if(fb==0 || fb==1) {
                                    level=4;
                                    if(is_new && last) level=5;
                                }
                            }
                        }
                    }
                }
            }
        }
        for(int m:{index,4}) for(int p=0;p<=(edge==0);++p) {
            auto& z=totals[m][p];
            auto& q=z.cnt;
            ++q[Total];q[Chance]+=gap>0;
            ++q[flag];
            if(flag==Saved) {
                z.source(5,b.id);
                q[Joint]+=ya==-1;
                q[UnknownCut]+=ab==-2 || ba==-2;
                q[LostTest]+=fa==-2 || fb==-2 || cb==-2 || (cb==-1 && ca==-2);
            }
            if(flag==Lost) z.source(6,b.id);
            for(int r=0;r<level;++r) {++q[R1+r];z.source(r,b.id);}
            if(level>=4) {
                q[Fails]+=fb==1;
                q[Fades]+=fb==0;
                q[OtherAlive]+=(fa==2 && fb==0);
            }
        }
        int sample=flag==Lost?6:flag==Saved?level:-1;
        bool report=sample>=0 && !printed[index][sample];
        if(report) printed[index][sample]=true;
        if(level>=4) report=true;
#ifdef EVERY_CONTACT
        report=true;
#endif
        if(report) {
            std::cout<<"Y "<<b.n<<' '<<b.id<<' '<<draw<<' '<<life<<' '<<edge<<' '<<i
                     <<' '<<base.head<<' '<<base.n<<' '<<d<<' '<<k<<' '<<times[k-1]<<' '<<w
                     <<' '<<y<<' '<<is_new<<' '<<last<<' '<<by<<' '<<gap<<' '<<reader
                     <<' '<<yr<<' '<<nr<<' '<<ab<<' '<<ba<<' '<<aside<<' '<<ca<<' '<<cb
                     <<' '<<fa<<' '<<fb<<' '<<flag<<' '<<level<<'\n';
        }
    }
}
void flush(int n,int low) {
    for(int j=0;j<5;++j) for(int p=0;p<2;++p) {
        std::cout<<"P "<<n<<' '<<low<<' '<<(j==4?0:ks[j])<<' '<<p;
        for(auto a:totals[j][p].cnt) std::cout<<' '<<a;
        std::cout<<'\n';totals[j][p]={};
    }
    for(auto& row:printed) for(auto&& flag:row) flag=false;
}
}
