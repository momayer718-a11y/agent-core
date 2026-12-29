// Independent denominator audit. Look backward from the first wet scan of each edge.
// Only four incoming velocities can put the light cart at the opposite cell at that time.
// Work with absolute expiry dates, not remaining-life decrements.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <map>
#include <tuple>
#include <vector>
using namespace std;
using U = uint64_t;
constexpr int n = 78, cap = 32768;
struct Way { int z, label; };
struct Map {
    Way step[144];
    Map(U bits) {
        int vx[] = {1,0,-1,0}, vy[] = {0,1,0,-1};
        for(int z=0; z<144; ++z) {
            int x=z/4%6, y=z/24;
            int sign=(bits & (U(1)<<(z/4)))?1:-1;
            int dx=sign*vy[z%4], dy=sign*vx[z%4];
            int X=(x+dx+6)%6, Y=(y+dy+6)%6;
            int side=dx>0?0:dy>0?1:dx<0?2:3;
            step[z]={24*Y+4*X+side, y==0 && dx?(dx<0?X:x):-1};
        }
    }
};
struct Track {
    int z, now;
    array<int,6> due;
    bool wet(int label) const { return due[label]>now; }
    bool can() const { return (now+3)%6==z/4; }
    bool signal() const { return wet(now%6) && can(); }
    U relative() const {
        U out=now%6;
        for (int d:due) out=out*33+max(0,d-now);
        return out*145+z;
    }
    void go(const Map& m,int life,int suppress=-1,int also=-1) {
        Way w=m.step[z]; z=w.z; ++now;
        if(w.label>=0 && w.label!=suppress) due[w.label]=now+life;
        if(also>=0) due[also]=now+life;
    }
};
static Track heavy[144][n], light[144][n], hist[cap];
static int prior[n][144];
static U cellset[144], code[cap];
enum Condition { Natural, Lose, SilenceAfter, NoWrite, Disable };
struct Trace {
    const Map& b;
    const Map& f;
    int life, target;
    vector<Track> ring;
    int check(Track s,int last,Condition mode) {
        for(int j=0;j<cap;++j) {
            bool flip=s.signal();
            if(mode==Lose && !j) flip=false;
            if(s.now%6==target && (mode==Disable || (mode==SilenceAfter && j))) flip=false;
            s.go(flip?f:b,life,mode==NoWrite?target:-1,j?-1:last);
            if(!s.wet(target)) return 1;
            // Distinct encodings use a mixed radix; check all prior positions.
            code[j]=s.relative();
            for(int t=0;t<j;++t) if(code[t]==code[j]) {
                if(mode==Natural) ring.assign(hist+t,hist+j);
                return 0;
            }
            if(mode==Natural) hist[j]=s;
        }
        return -1;
    }
    bool pass(Track s,int last,bool first) {
        for(Condition c:{NoWrite,first?SilenceAfter:Disable,Lose}) {
            int result=check(s,last,c);
            assert(result>=0);
            if(!result) return false;
        }
        return true;
    }
};
using Row=array<int,6>;
void rebuild(int seed,U amask,U bmask,int life) {
    Map a(amask),b(bmask),f(~bmask);
    for(int i=0;i<144;++i) {
        Track h{i,0,{}},l=h;
        cellset[i]=0;
        for(int t=0;t<n;++t) {
            heavy[i][t]=h;
            light[i][t]=l;
            prior[t][l.z]=i;
            cellset[i]|=U(1)<<(l.z/4);
            h.go(a,life); l.go(b,life);
        }
    }
    int contacted=0,continuous=0,hits=0,firstTests=0,allTests=0;
    map<pair<int,U>,Row> groups;
    Trace sim{b,f,life,0,{}};
    for(int i=0;i<144;++i) {
        bool used[6]={};
        for(int t=1;t<n;++t) {
            auto h=heavy[i][t]; int x=t%6;
            if(used[x] || !h.wet(x)) continue;
            used[x]=true;
            for(int d=0;d<4;++d) {
                int j=prior[t][4*((x+3)%6)+d];
                if((cellset[j]>>x&1)||(cellset[j]>>((x+1)%6)&1)) continue;
                auto start=light[j][t];
                assert(start.can() && !start.wet(x));
                bool allowed=true;
                for(int u=t-1;u>=0;--u) {
                    const Track& v=light[j][u];
                    if(v.can() && (v.wet(u%6) || heavy[i][u].wet(u%6))) {
                        allowed=false;break;
                    }
                }
                if(!allowed) continue;
                ++contacted;
                for(int e=0;e<6;++e) start.due[e]=max(start.due[e],h.due[e]);
                int last=a.step[h.z].label;
                sim.target=x;
                int result=sim.check(start,last,Natural);
                assert(result>=0);
                if(result) continue;
                ++continuous;
                vector<Track> activations;
                for(auto r:sim.ring) if(r.now%6==x && r.signal()) activations.push_back(r);
                if(activations.empty()) continue;
                ++hits;
                if(!sim.pass(start,last,true)) continue;
                ++firstTests;
                bool ok=true;
                for(auto r:activations) if(!sim.pass(r,-1,false)) {ok=false;break;}
                if(!ok) continue;
                ++allTests;
                U point=0;
                for(auto r:sim.ring) point=max(point,r.relative());
                auto& group=groups[{x,point}];
                if(!group[5] || make_pair(i,j)<make_pair(group[0],group[1]))
                    group={i,j,t+1,x,int(sim.ring.size()),group[5]};
                ++group[5];
            }
        }
    }
    cout<<life<<' '<<seed<<' '<<contacted<<' '<<continuous<<' '<<hits<<' '
        <<firstTests<<' '<<allTests<<' '<<0<<' '<<groups.size()<<'\n';
    vector<Row> sorted;
    for(auto& entry:groups) sorted.push_back(entry.second);
    sort(sorted.begin(),sorted.end());
    for(auto v:sorted) cout<<v[0]<<' '<<v[1]<<' '<<v[2]<<' '<<v[3]<<' '<<v[4]<<' '<<v[5]<<'\n';
}
int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    int seed,life;U a,b;
    while(cin>>seed>>a>>b>>life) rebuild(seed,a,b,life);
    return cin.eof()?0:1;
}
