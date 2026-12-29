// Count completed physical families by following each of the six paths backwards.
// Compile with a C++17 compiler. Read team.csv on stdin. Print one certificate per table.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include <stdexcept>
using namespace std;
using Bits=uint64_t;

struct Move {int to, mark;};
Move go[2][144];
int revCell[144];
void fillRoads() {
    const int dx[4]={1,0,-1,0},dy[4]={0,1,0,-1};
    for(int u=0;u<144;u++) {
        int x=u/4%6,y=u/24,d=u%4;
        revCell[u]=((x-dx[d]+6)%6)+6*((y-dy[d]+6)%6);
        for(int m=0;m<2;m++) {
            int k=(m?1:3)-d;
            // Reflect the two components. A right-going ray turns down on type one.
            int out=(k+4)%4;
            int a=(x+dx[out]+6)%6,b=(y+dy[out]+6)%6;
            int tag=(y==0 && b==0)?(dx[out]>0?x:a):-1;
            go[m][u]={4*(b*6+a)+out,tag};
        }
    }
}
inline int pane(Bits bits,int u) {return (bits>>(u/4))&1;}
struct Frame {int z; array<int,6> due;};
struct Past {Bits key; int count;};
enum Mode {LIVE,SKIP,LATER,NEVER,BAN};
template<Mode mode>
int test(Bits bits,int life,Frame start,Frame* active=nullptr){
    // All control restarts are at phase zero. Compare complete states there.
    Past seen[5462];
    int used=0,hits=0,z=start.z;
    auto due=start.due;
    for(int t=0;t<32768;t++){
        int x=t%6;
        bool act=z/4==(x+3)%6 && due[x]>t;
        if(x==0){
            if(t || mode==LIVE || mode==NEVER || mode==BAN) {
                Bits key=z;
                for(int a:due)key=(key<<5)|max(0,a-t);
                for(int j=0;j<used;j++)if(seen[j].key==key){
                    if(mode==LIVE && hits-seen[j].count!=1)
                        throw runtime_error("unexpected hit count");
                    return 0;
                }
                seen[used++]={key,hits};
            }
            if((mode==SKIP && !t)||(mode==LATER && t)||mode==NEVER)act=false;
            if(mode==LIVE && act){
                ++hits;
                active->z=z;
                for(int i=0;i<6;i++)active->due[i]=max(0,due[i]-t);
            }
        }
        auto m=go[pane(bits,z)^int(act)][z];
        if(m.mark>=0 && !(mode==BAN && m.mark==0))due[m.mark]=t+1+life;
        z=m.to;
        if(due[0]<=t+1)return t+1;
    }
    throw runtime_error("unresolved control");
}

struct Segment {
    int from,dir,to,heading,low,high;
};
struct Audit {
    array<Segment,6> paths;
    int life=0,p=0,e=0,miss=0,mute=0;
    Bits leaves=0, weight=0, witness=0, varying=0, every=0;
    void replay(Bits b) {
        int z=0;
        if(!p)z=e==2?12:14;
        else z=go[pane(b,13)][13].mark==e?13:15;
        int origin=revCell[z],prev=-1;
        for(int a=4*origin;a<4*origin+4;a++)if(go[pane(b,a)][a].to==z)prev=a;
        if(prev<0)throw runtime_error("missing predecessor");
        auto move=go[pane(b,prev)][prev];
        if(move.mark!=(p?-1:e))throw runtime_error("unexpected track");
        int u=z;
        do{
            if(u/4<2)throw runtime_error("orbit touched endpoint");
            u=go[pane(b,u)][u].to;
        }while(u!=z);
        // The heavy cart crosses edge zero on the dry tick. Its next move
        // is vertical, so it leaves no second track at the time it disappears.
        Frame first{move.to,{life,0,0,0,0,0}},active{};
        if(move.mark>=0)first.due[move.mark]=life;
        if(test<LIVE>(b,life,first,&active) || test<SKIP>(b,life,first)!=miss ||
           test<LATER>(b,life,first)!=mute || test<BAN>(b,life,first)!=life)
            throw runtime_error("failed handoff tests");
        int skip=test<SKIP>(b,life,active);
        int stop=test<NEVER>(b,life,active);
        int dry=test<BAN>(b,life,active);
        every+=skip>0 && stop>0 && dry>0;
    }
    void extend(int id, Bits known, Bits board) {
        if(id==6) {
            leaves++;
            Bits free=((Bits(1)<<36)-1)^known;
            if(leaves==1){witness=board; varying=free;}
            for(Bits add=free;;add=(add-1)&free) {
                replay(board|add);
                weight++;
                if(!add)break;
            }
            return;
        }
        Segment s=paths[id];
        walk(id,s.from,0,s.dir,0,1,known,board);
    }
    void walk(int id,int x,int y,int dx,int dy,int time,Bits known,Bits board) {
        auto s=paths[id];
        while(true) {
            bool back=time>1 && !y;
            if(back ? (x!=s.to || time<s.low) : time==s.high)return;
            Bits b=Bits(1)<<(6*y+x);
            if(!(known&b)){
                walk(id,x,y,dx,dy,time,known|b,board|b);
                known|=b;
            }
            int turn=(board&b)?1:-1;
            swap(dx,dy);
            dx*=turn;
            dy*=turn;
            if(back){
                if(dx==s.heading)extend(id+1,known,board);
                return;
            }
            x=(x+dx+6)%6;
            y=(y+dy+6)%6;
            ++time;
        }
    }
    void count(const string& f,const string& steps) {
        int slack=18;
        for(char a:steps)slack-=a-'0';
        if(slack<0 || f.size()!=6 || steps.size()!=6)throw runtime_error("length");
        for(int j=0;j<6;j++) {
            int i=f[j]-'0', k=steps[j]-'0';
            // The forward horizontal step over i leaves the row's first endpoint of parity p.
            // In reverse, it reaches that endpoint. The final reverse step crosses j.
            int from=(i+(i%2!=p))%6, to=(j+(j%2==p))%6;
            paths[j]={from,i%2==p?-1:1,to,j%2==p?-1:1,4*k,
                      4*(k+(k==1+life/4 ? slack:0))};
        }
        sort(paths.begin(),paths.end(),[](auto& a,auto& b){
            if(a.low!=b.low)return a.low<b.low;
            if(a.from!=b.from)return a.from>b.from;
            return a.dir>b.dir;
        });
        extend(0,0,0);
    }
};
int main(){
    fillRoads();
    string line;
    if(!getline(cin,line) || line.find("life,p,edge,next,length,")!=0)
        throw runtime_error("header");
    cout<<"life,p,edge,next,length,leaves,weight,every,bits,free"<<endl;
    while(getline(cin,line)){
        vector<string> fields;
        istringstream input(line);
        string z;
        while(getline(input,z,','))fields.push_back(z);
        if(fields.size()!=14)throw runtime_error("fields");
        if(stoi(fields[9]))continue; // respect original limits; no extrapolation
        Audit a;
        a.life=stoi(fields[0]); a.p=stoi(fields[1]); a.e=stoi(fields[2]);
        a.miss=stoi(fields[6]);a.mute=stoi(fields[7]);
        if(fields[5]!="1")throw runtime_error("expected one target hit");
        a.count(fields[3],fields[4]);
        if(a.leaves!=stoull(fields[10]) || a.weight!=stoull(fields[11])
           || a.every!=stoull(fields[12]))
            throw runtime_error("reverse differs "+fields[3]+" "+fields[4]);
        for(int j=0;j<5;j++)cout<<fields[j]<<',';
        cout<<a.leaves<<','<<a.weight<<','<<a.every<<','<<a.witness<<','<<a.varying<<endl;
    }
}
