// Two paths per arm. Endpoint scoring is separate from the physical update.
#include "arrival.hpp"
#include <string>
#include <set>
#include <map>
using namespace arrivals;
using std::cout;
using std::string;
using Four=std::array<int,4>;
using Scores=std::array<int,5>;
struct Machine {
    int n,w,a,c,h,mode;
    int bit(int t) const {return (w>>((t%n+n)%n))&1;}
    int dist(int i) const {return a + (mode? mode : ((i%2)?1:-1));}
    int end() const {return mode<0?a-1:a+1;}
    int jobs() const {return __builtin_popcount(w);}
    void key() const {cout<<mode<<" "<<n<<" "<<w<<" "<<a<<" "<<c<<" "<<h;}
};
struct State {
    int due,left,right,jobs,wait,pos;
    Four stock;
    bool operator==(const State& x) const {
        return jobs==x.jobs && pos==x.pos && wait==x.wait && stock==x.stock &&
               due==x.due && left==x.left && right==x.right;
    }
};
struct Event {int cam,hit,demand,l,r; Four feed,take,spill;};

template <class Signal>
int flight(int d,Signal pulse) {
    int v=0;
    for(int k=1;k<=d;k++) v|=pulse(-k)<<(k-1);
    return v;
}
inline int put(int v,int b,int d){return ((v*2)+b)&((1<<d)-1);}
State start(const Machine& m){
    auto pulse=[&](int t){return m.bit(t);};
    int init=flight(m.end(),pulse);
    State f{flight(m.a,pulse),init,init,0,0,0,{}};
    for(int i=0;i<4;i++)
        f.stock[i]=m.dist(i)<m.a?m.bit(-m.a):1-m.bit(-m.a-1);
    return f;
}
// l and r are the two upstream emissions. The four arrivals still come
// from the old pipes on this tick, even when sources have just been swapped.
State step(const Machine& m,State s,int x,int l,int r,int hit,bool cart,Event& u){
    int ask=s.due>>(m.a-1);
    u.cam=x;u.hit=hit;u.demand=ask;u.l=l;u.r=r;
    int move=0,total=0;
    for(int i=0;i<4;i++){
        int side=i<2?1:-1;
        int raw=((i<2?s.left:s.right)>>(m.dist(i)-1))&1;
        int v=s.stock[i]+(s.pos==side*m.h?0:raw);
        int taken=ask && v;
        int loss=v-taken>m.c;
        u.feed[i]=raw;u.take[i]=taken;u.spill[i]=loss;
        s.stock[i]=v-taken-loss;
        move+=side*loss;total+=taken;
    }
    s.jobs+=x-hit;s.wait=cart && total>0;
    s.pos=std::clamp(s.pos+move,-m.h,m.h);
    s.due=put(s.due,hit,m.a);
    s.left=put(s.left,l,m.end());s.right=put(s.right,r,m.end());
    return s;
}
struct Run {
    std::vector<State> f;
    std::vector<Event> e;
    int pre=0,last=0;
    int period() const{return last-pre;}
    // Physical state equality plus the phase of both drivers.
    template <class Signal>
    int run(const Machine& m,State z,int t0,int clock,Signal v,bool swap=false,
            bool cart=true,bool double_live=false){
        assert(clock%m.n==0);
        f.clear();e.clear();pre=last=CUTOFF;
        for(int i=0;i<CUTOFF+clock;i++){
            f.push_back(z);
            if(i%clock==0) {
                for(int k=i-clock;k>=0;k-=clock) if(f[k]==z) {
                    int p=i-k,lo=-1,hi=k;
                    while(hi-lo>1) {
                        int j=(lo+hi)/2;
                        if(f[j]==f[j+p]) hi=j;else lo=j;
                    }
                    if(hi+p>CUTOFF) return 3;
                    pre=hi;last=hi+p;
                    return choice(m);
                }
            }
            int x=m.bit(t0+i),hit=!z.wait && (z.jobs+x>0);
            int other=double_live?hit:v(i);
            Event evt;
            z=step(m,z,x,swap?other:hit,swap?hit:other,hit,cart,evt);
            e.push_back(evt);
        }
        return 3;
    }
    int choice(const Machine& m) const{
        Four sent{};
        int g=f[pre].pos;
        for(int i=pre;i<last;i++){
            if(f[i].pos!=g) return 2;
            for(int k=0;k<4;k++) sent[k]+=e[i].take[k];
        }
        int b=period()/m.n*m.jobs();
        if(g==-m.h && sent==Four{b,b,0,0}) return 0;
        if(g==m.h && sent==Four{0,0,b,b}) return 1;
        return 2;
    }
    string word()const {
        string w;
        for(int i=pre;i<last;i++)w+=char('0'+e[i].hit);
        return w;
    }
};
static Run home,test,control;
int index(int t,int p){return (t%p+p)%p;}
State at(const Machine& m,const string& v,int j,bool mirror){
    State f=home.f[home.pre+index(j,home.period())];
    assert(f.pos==-m.h && f.stock[2]==0 && f.stock[3]==0);
    f.right=flight(m.end(),[&](int t){return v[index(j+t,home.period())]-'0';});
    if(mirror){
        std::swap(f.left,f.right);
        std::swap(f.stock[0],f.stock[2]);std::swap(f.stock[1],f.stock[3]);f.pos=-f.pos;
    }
    return f;
}
static std::set<string> seen;
string bits(const Four& v){
    string b;for(auto j:v)b+=char('0'+j);return b;
}
void row(string label,int t,const Run& a,int i) {
    const auto& f=a.f[i];const auto& u=a.e[i];
    cout<<"T "<<label<<" "<<t<<" "<<f.jobs<<" "<<f.wait<<" "<<f.pos
        <<" "<<bits(f.stock)<<" "<<u.cam<<" "<<u.hit<<" "<<u.demand<<" "<<u.l<<" "<<u.r
        <<" "<<bits(u.feed)<<" "<<bits(u.take)<<" "<<bits(u.spill)<<" "<<a.f[i+1].pos<<"\n";
}
void witness(const Machine& m,string tag,const string& v,int r,int j,int grade){
    string label=tag+"_"+std::to_string(m.mode)+"_"+std::to_string(grade);
    if(!seen.insert(label).second)return;
    cout<<"W "<<label<<" ";m.key();cout<<" "<<home.pre<<" "<<home.period()<<" "<<home.word()
        <<" "<<v<<" "<<r<<" "<<j<<" "<<grade<<" "<<test.pre<<" "<<test.period()<<"\n";
    for(int t=0;t<std::min(test.last,128);++t) row(label,t,test,t);
}
Scores challenge(const Machine& m,const string& y,const string& v,string label,int r){
    const int p=home.period();Scores result{};
    for(int j=0;j<p;j++){
        auto foreign=[&](int k){return v[index(j+k,p)]-'0';};
        State before=at(m,v,j,false);
        Event e;
        int x=m.bit(home.pre+j);
        int hit=!before.wait && (x+before.jobs>0);
        State idle=step(m,before,x,hit,foreign(0),hit,true,e);
        assert(idle==at(m,v,j+1,false));
        int side=test.run(m,before,home.pre+j,p,foreign,true);
        int grade=side==0?2:(side==2?3:4);
        if(side==1) {
            grade=(test.f[test.pre]==at(m,v,j+test.pre,true))?0:1;
            if(!grade) assert(test.period()==p);
        }
        if(y==v) {
            assert(grade==2 && test.pre==0 && test.period()==p);
            for(int t=0;t<p;t++)assert(test.f[t]==at(m,v,j+t,false));
        }
        result[grade]++;
        witness(m,label,v,r,j,grade);
    }
    return result;
}
void count(const Scores& s){for(int x:s)cout<<" "<<x;cout<<"\n";}
static Machine target{};
static int rank_best=4;
void candidate(const Machine& m){
    const int p=home.period();
    string y=home.word();
    int total=0,strict=0,loose=0;
    cout<<"H ";m.key();cout<<" "<<home.pre<<" "<<p<<" "<<y<<"\n";
    for(int r=0;r<p;r++){
        string v=y.substr(r)+y.substr(0,r);
        Scores s=challenge(m,y,v,(v==y?"same":"shift"),r);
        cout<<"D ";m.key();cout<<" "<<p<<" "<<r<<" "<<(v==y);
        count(s);
        if(v!=y){total++;strict+=s[0]==p;loose+=s[0]+s[1]==p;}
    }
    assert(total);
    int rank=strict==total?1:(loose==total?2:3);
    cout<<"A ";m.key();cout<<" "<<total<<" "<<strict<<" "<<loose<<" "<<rank<<"\n";
    if(!m.mode && p<=16 && rank<rank_best){target=m;rank_best=rank;}
}
void stress(){
    if(rank_best==4) return;
    Machine m=target;
    int cold=home.run(m,start(m),0,m.n,[&](int t){return m.bit(t);});
    assert(cold==0);
    int p=home.period();
    string y=home.word();
    std::map<string,int> shifts;
    for(int r=p-1;r>=0;r--)shifts[y.substr(r)+y.substr(0,r)]=r;
    int weight=std::count(y.begin(),y.end(),'1');
    for(int mask=0;mask<(1<<p);mask++) if(__builtin_popcount((unsigned)mask)==weight) {
        string v;
        for(int k=0;k<p;k++)v+=char('0'+((mask>>k)&1));
        int r=shifts.count(v)?shifts.at(v):-1;
        Scores s=challenge(m,y,v,"other",r);
        cout<<"S ";m.key();cout<<" "<<p<<" "<<y<<" "<<mask<<" "<<v<<" "<<r;
        count(s);
    }
}
int main(){
    for(int mode:{0,-1,1})for(int n=3;n<=11;n++)for(int w=1;w<(1<<n);w++){
        Config key(n,w,1,1,1);
        if(!key.unique() || key.cog()!=w)continue;
        Scores all{};
        int uniform=0;
        for(int a=2;a<=n+1;a++)for(int c=1;c<=2;c++)for(int h=1;h<=3;h++){
            Machine m{n,w,a,c,h,mode};
            std::array<int,4> freq{};
            // Finish with the smallest integer rotation in home.
            for(int r=n-1;r>=0;r--){
                m.w=((w>>r)|(w<<(n-r)))&((1<<n)-1);
                State z=start(m);
                auto clock=[&](int t){return m.bit(t);};
                int plain=control.run(m,z,0,n,clock,false,false);
                assert(plain==2 && control.pre==0 && control.period()==n);
                int common=control.run(m,z,0,n,clock,false,true,true);
                assert(common==2 || common==3);
                for(int i=0;i<=control.last;i++)assert(control.f[i].pos==0);
                int pick=home.run(m,z,0,n,clock);
                freq[pick]++;all[pick]++;all[4]+=common==3;
                string label="start_"+std::to_string(mode)+"_"+std::to_string(pick);
                if(seen.insert(label).second){
                    cout<<"B "<<label<<" ";m.key();cout<<" "<<home.pre<<" "<<home.period()<<"\n";
                    for(int i=0;i<std::min(128,home.last);i++)row(label,i,home,i);
                }
            }
            if(freq[0]==n){uniform++; candidate(m);}
        }
        cout<<"F "<<mode<<" "<<n<<" "<<w<<" "<<uniform;count(all);
    }
    stress();
}
