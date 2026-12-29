// A second enumeration of the one-strip panel. No file I/O. Compile with C++17.
// From every partial board, start over. A trace asks for one unassigned mirror at a time.
// Positions are encoded as cell and velocity; the rod's phase and each remaining lifetime are stored in a single key.
#include <array>
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <map>
#include <tuple>
#include <stdexcept>
using namespace std;
using U = uint64_t;
using Q = array<int,5>;
constexpr int cap = 32768, budget = 8000000;
constexpr U full = (U(1)<<36)-1;

struct State {
    int cell, dx, dy, phase, row[6];
    U key() const {
        U word = (cell*6+phase)*9+(dx+1)*3+dy+1;
        for(int x: row) word = word*17+x;
        return word;
    }
    void move(int side) {
        int x = cell%6, y = cell/6;
        int tmp = dx;
        dx = side ? dy : -dy;
        dy = side ? tmp : -tmp;
        int x1 = (x+dx+6)%6;
        cell = (y+dy+6)%6*6+x1;
        for(int& t:row) t -= t!=0;
        if(!y && dx) row[dx>0?x:x1] = 16;
        phase = (phase+1)%6;
    }
};
struct Outcome {int gap,period,hits,ask;};
struct Mark { U key; int count; };
static Mark memory_[cap];

struct Review {
    int dir, nodes = 0;
    U failed=0,quiet=0,active=0,partial=0,timeout=0,control=0,both=0,strong=0;
    map<Q,U> classes;
    map<pair<int,int>,U> leaves;
    State initial() const {
        static const int xx[]={1,0,-1,0}, yy[]={0,1,0,-1};
        return {3,xx[dir],yy[dir],0,{16,0,0,0,0,0}};
    }
    Outcome trace(U bits, U open, int kind) const {
        auto s=initial();
        int count=0;
        for(int t=0;t<cap;++t) {
            U key=s.key();
            // Compare at equal rod phases. The controls can return to the opening state
            // without repeating the intervention on step zero.
            for(int j=t-6; j>=int(kind!=0); j-=6)
                if(memory_[j].key==key) return {0,t-j,count-memory_[j].count,-1};
            memory_[t]={key,count};
            if(open>>s.cell&1) return {0,0,0,s.cell};
            bool deflect=s.row[s.phase] && s.cell==(s.phase+3)%6;
            if((kind==1 && !t)||(kind==2 && t && !s.phase)) deflect=false;
            if(deflect && !s.phase) ++count;
            s.move(int(bits>>s.cell&1)!=deflect);
            if(!s.row[0])return {t+1,0,0,-1};
        }
        return {-1,0,0,-1};
    }
    int orbit(U bits,U open) const {
        auto s=initial();
        auto init=s;
        do {
            if(s.cell<=1)return -2;
            if(open>>s.cell&1)return s.cell;
            s.move(int(bits>>s.cell&1));
        } while(s.dx!=init.dx || s.dy!=init.dy || s.cell!=init.cell);
        return -1;
    }
    void split(U bits,U open,int pos,int n) {
        if(nodes==budget){
            partial+=U(1)<<n;
            ++leaves[{3,36-n}];
            return;
        }
        ++nodes;
        U bit=U(1)<<pos;
        resolve(bits,open-bit,n-1);
        resolve(bits+bit,open-bit,n-1);
    }
    void resolve(U bits,U open,int n) {
        U m=U(1)<<n;
        auto a=trace(bits,open,0);
        if(a.ask>=0)return split(bits,open,a.ask,n);
        if(a.gap<0){timeout+=m;++leaves[{4,36-n}];return;}
        if(a.gap){failed+=m;++leaves[{0,36-n}];return;}
        if(!a.hits){quiet+=m;++leaves[{1,36-n}];return;}
        int far=orbit(bits,open);
        if(far>=0)return split(bits,open,far,n);
        auto b=trace(bits,open,1);
        if(b.ask>=0)return split(bits,open,b.ask,n);
        auto c=trace(bits,open,2);
        if(c.ask>=0)return split(bits,open,c.ask,n);
        active+=m;
        ++leaves[{2,36-n}];
        classes[{int(far==-1),b.gap,c.gap,a.period,a.hits}]+=m;
        if(b.gap<0 || c.gap<0)control+=m;
        if(b.gap>0 && c.gap>0){
            both+=m;
            if(far==-1)strong+=m;
        }
    }
    void report() const {
        if(failed+quiet+active+partial+timeout!=full+1) throw logic_error("weights");
        cout<<"panel,"<<dir<<','<<nodes<<','<<nodes+1<<','<<failed<<','<<quiet<<','<<active
            <<','<<both<<','<<strong<<','<<partial<<','<<timeout<<','<<control<<'\n';
        const char* labels[]={"gap","quiet","active","budget","cap"};
        for(auto& [k,w]:leaves)
            cout<<"tree,"<<dir<<','<<labels[k.first]<<','<<k.second<<','<<w<<','<<(w<<(36-k.second))<<'\n';
        for(auto& [k,w]:classes){
            cout<<"active,"<<dir;
            for(int a:k)cout<<','<<a;
            cout<<','<<w<<'\n';
        }
        cout<<flush;
    }
};

int main(){
    for(int d=0;d<4;d++){
        Review z{};
        z.dir=d;
        z.resolve(0,full,36);
        z.report();
    }
}
