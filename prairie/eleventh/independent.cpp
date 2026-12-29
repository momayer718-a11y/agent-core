// Independent census of the larger local boards. No production simulator is imported.
// Store ages, use turn tables, count actual departures under each intervention.
// Unlike the production screen, evaluate a whole masked spell even before its first read.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <vector>
using Word=std::uint64_t;
using Byte=std::uint8_t;
constexpr int maximum=8192;
constexpr int K[4]={2,3,4,8};
struct State {
    std::array<Byte,36> age;
    Byte p[2];
    bool operator==(const State& b) const {
        return p[0]==b.p[0] && p[1]==b.p[1] && age==b.age;
    }
    int by(int j) const {return int(p[0]/4==j)+2*int(p[1]/4==j);}
};
struct Slot { State state; int t; Word gen; };
static Slot slots[32768];
Word gen=0;
int earlier(const State& s,int time) {
    unsigned m=s.p[0]*151+s.p[1];
    for(int j=0;j<36;j+=6) {
        m=m*65599u+unsigned(s.age[j]*7+s.age[j+1]*163+s.age[j+2]*907+
                             s.age[j+3]*1153+s.age[j+4]*2221+s.age[j+5]*5197);
    }
    unsigned index=(m^(m>>16))&32767;
    while(slots[index].gen==gen) {
        if(slots[index].state==s) return slots[index].t;
        index=(index+1)&32767;
    }
    slots[index]={s,time,gen};
    return -1;
}
int n,L;
Byte go[144][2];
void install(Word mask) {
    const int to[2][4]={{3,2,1,0},{1,0,3,2}};
    const int dx[]={1,0,-1,0},dy[]={0,1,0,-1};
    for(int t=0;t<n*n;++t) {
        for(int d=0;d<4;++d) for(int wet=0;wet<2;++wet) {
            int f=to[int(mask%2)!=wet][d];
            int a=(n+t/n+dy[f])%n,b=(n+t%n+dx[f])%n;
            go[t*4+d][wet]=4*(a*n+b)+f;
        }
        mask/=2;
    }
}
State step(State s,int skip=-1,int ignore=-1) {
    int v[2]={s.p[0]/4,s.p[1]/4};
    for(int j=0;j<2;++j) s.p[j]=go[s.p[j]][s.age[v[j]]<L && v[j]!=ignore];
    for(auto& a:s.age) a=std::min(Byte(L),Byte(a+1));
    for(int i:v) if(i!=skip) s.age[i]=0;
    return s;
}
// Negative codes: -1 proven continuous, -2 censored.
int first_dry(State s,int y,int ignore=-1) {
    ++gen;
    for(int j=0;j<=maximum;++j) {
        if(s.age[y]==L) return j;
        if(earlier(s,j)>=0) return -1;
        if(j<maximum) s=step(s,-1,ignore);
    }
    return -2;
}
struct Orbit {
    int entry;
    std::vector<State> rows;
    bool build(State s) {
        rows.clear();++gen;
        for(int j=0;j<=maximum;++j) {
            entry=earlier(s,j);
            if(entry>=0) return true;
            if(j==maximum) break;
            rows.push_back(s);
            s=step(s);
        }
        return false;
    }
    int fate(int y) const {
        bool wet=false,dry=false;
        for(int j=entry;j<int(rows.size());++j) {
            if(rows[j].age[y]==L) dry=true;
            else wet=true;
        }
        return !wet?0:dry?1:2;
    }
    bool needed(int src,int dest) const {
        bool read=false;
        for(int j=int(rows.size())-1;j>=entry;--j) if(rows[j].by(src)) {
            int u=first_dry(rows[j],dest,src);
            assert(u!=-2);
            if(u==-1) return false;
            read=true;
        }
        return read;
    }
};
static Orbit initial, restored, failed;
static std::vector<State> timeline;
using Bin=std::array<long long,18>;
static Bin checks[4][2];
static std::array<long long,6> inputs{};
int id,draw,phase;

void compare_both(int a,int b,int index,bool first_use,bool late) {
    State last=timeline.back();
    // Independently find the first change in either cart. Mask just that read.
    State on=step(last),off=step(last,a);
    State x=on,y=off;
    int changed=0,reader=0;
    for(int j=1;j<=L;++j) {
        State high=step(x),low=step(y);
        if(high.p[0]!=low.p[0] || high.p[1]!=low.p[1]) {
            changed=1;reader=x.by(a);
            assert(reader && high.age==low.age && step(x,-1,a)==low);
            break;
        }
        x=high;y=low;
    }
    if(!changed) assert(x==y);
    int r=first_dry(on,b);
    int f=first_dry(off,b);
    assert(r!=-2 && f!=-2);
    Bin add{};
    add[0]=1;add[1]=changed;
    int what=r<0?(f<0?4:2):f<0?3:r>f?5:r<f?6:7;
    ++add[what];
    if(what==2) {
        assert(changed && restored.build(on));
        if(first_dry(on,a)==-1) {
            ++add[9];
            if(restored.needed(a,b) && restored.needed(b,a)) {
                ++add[11];
                int writer=last.by(a);
                if(writer!=3) {
                    State side=step(last,last.p[writer==1?1:0]/4);
                    int da=first_dry(side,a), db=first_dry(side,b);
                    assert(db!=-2 && (da!=-2 || db!=-1));
                    if(da== -1 && db== -1) {
                        ++add[12];
                        if(reader+writer==3) {
                            ++add[13];
                            assert(failed.build(off));
                            int fb=failed.fate(b);
                            if(fb!=2) {
                                ++add[14];++add[fb?16:17];
                                add[15]=int(first_use && late);
                                std::cout<<"V "<<n<<' '<<id<<' '<<draw<<' '<<L<<' '<<a<<' '
                                         <<phase<<' '<<K[index]<<' '<<b<<' '<<fb<<' '<<failed.fate(a)
                                         <<' '<<add[15]<<' '<<f<<'\n';
                            }
                        }
                    }
                }
            }
        }
    }
    for(int bucket=0;bucket<=(a==0);++bucket)
        for(int j=0;j<18;++j) checks[index][bucket][j]+=add[j];
}

void incidence(int a,int index,Word spare,Word unseen,int dry,int last) {
    int t=int(timeline.size())-1;
    State s=step(timeline.back());
    while(spare) {
        int b=__builtin_ctzll(spare);
        spare&=spare-1;
        if(s.age[b]==L || timeline.back().age[b]==L) continue;
        int j=t;
        while(j>dry && timeline[j].age[b]<L) --j;
        if(timeline[j].age[b]<L) continue;
        State altered=timeline[j+1];
        int remaining=K[index]-1;
        for(int i=1;i<=j;++i) remaining-=bool(timeline[i].by(a));
        assert(remaining>=0);
        int read=-1;
        for(int h=j+1;h<=t;++h) {
            if(altered.by(b) && read<0) read=h;
            int skip=-1;
            if(altered.by(a) && remaining>0) {skip=a;--remaining;}
            altered=step(altered,skip,b);
            if(altered.age[a]<L) break;
        }
        if(altered.age[a]>=L) {
            assert(read>=0);
            compare_both(a,b,index,(unseen>>b)&1,read>last);
        }
    }
}

void split(State s,int a,Word spare,Word unseen) {
    timeline.clear();timeline.push_back(s);
    s=step(s,a);
    int dry=-1,order=1,last=0,index=0;
    // Almost all gaps are short. For long gaps detect repeats from step 32 onwards.
    ++gen;
    for(int t=1;t<maximum;++t) {
        timeline.push_back(s);
        if(dry<0 && s.age[a]==L) dry=t-1;
        if(s.by(a)) {
            if(dry<0) return;
            if(order==K[index]) {
                incidence(a,index,spare,unseen,dry,last);
                if(++index==4) return;
            }
            last=t;++order;++gen;
        }
        if(t-last>=32 && earlier(s,t)>=0) return;
        s=step(s,a);
    }
}

void experiment(int raw) {
    ++inputs[0];
    int m=4*n*n;
    State s{};
    s.age.fill(L);
    s.p[0]=raw/m;s.p[1]=raw%m;
    if(!initial.build(s)) {++inputs[1];return;}
    Word spare=(Word(1)<<(n*n))-1,unseen=spare;
    for(int i=0;i<int(initial.rows.size());++i) for(int p:initial.rows[i].p) {
        unseen&=~(Word(1)<<(p/4));
        if(i>=initial.entry) spare&=~(Word(1)<<(p/4));
    }
    if(!spare) {++inputs[2];return;}
    for(int a=0;a<n*n;++a) {
        if(initial.fate(a)!=2 || !initial.needed(a,a)) continue;
        ++inputs[3];
        for(int j=initial.entry;j<int(initial.rows.size());++j) {
            State t=initial.rows[j];
            if(t.by(a)==1 || t.by(a)==2) {
                phase=j-initial.entry;
                ++inputs[4];
                split(t,a,spare,unseen);
            } else if(t.by(a)) ++inputs[5];
        }
    }
}

int main() {
    std::ios::sync_with_stdio(false);std::cin.tie(nullptr);
    Word mask;
    while(std::cin>>n>>id>>mask) {
        install(mask);
        for(draw=0;draw<2;++draw) {
            int poses;
            if(!(std::cin>>poses)) return 2;
            for(L=6;L<=16;L+=2) experiment(poses);
        }
        if((id+1)%1024==0) {
            std::cout<<"I "<<n<<' '<<id-1023;
            for(auto v:inputs) std::cout<<' '<<v;
            std::cout<<'\n';inputs={};
            for(int j=0;j<4;++j) for(int z=0;z<2;++z) {
                std::cout<<"T "<<n<<' '<<id-1023<<' '<<K[j]<<' '<<z;
                for(auto v:checks[j][z]) std::cout<<' '<<v;
                std::cout<<'\n';checks[j][z]={};
            }
        }
    }
    return std::cin.eof()?0:1;
}
