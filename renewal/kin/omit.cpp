// Examine all graph sizes subject to the original per-socket budget.
// Each graph is generated once by its increasing list of edges.
#include "interval.hpp"
#include <map>
#include <numeric>

struct Census {
    Trace trace;
    // [wire count, lower numerator / denominator, upper numerator / denominator]
    std::map<std::array<int,5>,long long> freq;
    void test(int n,Board edges,Board relay) {
        Ratio a{},b{};
        if (!trace.solve(edges,relay,a,b)) return;
        const int i=std::gcd(a.n,a.d),j=std::gcd(b.n,b.d);
        ++freq[{n,a.n/i,a.d/i,b.n/j,b.d/j}];
    }
};

static unsigned degree[8];
static int first[28],second[28];
static Board edge[28],fans[256];
static std::vector<Census> trials;
static long long count=0;

static void graph(int start,Board wires,int n) {
    Board near=0;
    for (int i=0;i<8;++i)
        near |= fans[(wires>>(8*i))&255];
    ++count;
    for (Census &t:trials)
        t.test(n,wires,near&~wires);
    if (n==12) return;
    for (int k=start;k<28;++k) {
        int i=first[k],j=second[k];
        if (degree[i]==3 || degree[j]==3) continue;
        ++degree[i];
        ++degree[j];
        graph(k+1,wires|edge[k],n+1);
        --degree[i];
        --degree[j];
    }
}

int main() {
    int n;
    if (!(std::cin>>n) || n<1 || n>128) return 1;
    trials.resize(n);
    for (Census &trial:trials) if (!trial.trace.read()) return 2;
    for(int i=0,k=0;i<8;++i) for(int j=i+1;j<8;++j,++k) {
        first[k]=i;
        second[k]=j;
        edge[k]=links(1u<<k,true);
    }
    for(int r=0;r<256;++r) for(int i=0;i<8;++i)
        if((r>>i)&1) fans[r] |= Board(r)<<(8*i);
    graph(0,0,0);
    for(int i=0;i<n;++i) for(const auto &row:trials[i].freq) {
        std::cout<<i;
        for(int value:row.first) std::cout<<' '<<value;
        std::cout<<' '<<row.second<<'\n';
    }
    std::cout<<"done "<<count<<'\n';
    return std::cout?0:3;
}
