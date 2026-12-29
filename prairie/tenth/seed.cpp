// Reuse the unmodified trial and count each board pair only once per condition.
#define main grouped_totals
#include "screen.cpp"
#undef main

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    int seed, start=-1, length=0;
    Tally people={}, events={};
    U a,b;
    while(std::cin>>seed>>a>>b) {
        if(!length) start=seed;
        assert(seed==start+length && a<(1ULL<<36) && b<(1ULL<<36));
        Pair w(a,b);
        Tally local={};
        for(int i=0;i<8;++i) {
            int poses;
            if(!(std::cin>>poses)) return 2;
            for(int life:{16,20,24,28,32}) run(local,w,seed,i,life,poses);
        }
        ++length;
        for(int j=0;j<K;++j) {
            people[j]+=local[j]>0;
            events[j]+=local[j];
        }
    }
    if(!std::cin.eof() || !length) return 1;
    for(auto tally:{events,people}) {
        std::cout<<"S "<<start<<" "<<length;
        for(auto i:tally) std::cout<<" "<<i;
        std::cout<<"\n";
    }
    return 0;
}
