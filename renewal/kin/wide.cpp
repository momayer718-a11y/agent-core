// Cover every labelled graph, then retain solutions for each trace.
#include "interval.hpp"

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    Mask start,end;
    int n;
    if (!(std::cin>>start>>end>>n) || start>=end || end>size || n<1 || n>96) return 1;
    std::vector<Trace> traces(n);
    for (Trace &t: traces) if (!t.read()) return 2;
    std::array<Board,half> front{},back{};
    for (Mask k=0; k<half; ++k) {
        front[k]=links(k,true);
        back[k]=links(k<<14,true);
    }
    // Every common endpoint creates a clique on its incident sockets.
    // Only the strict upper triangle will be used by rule.diff().
    std::array<Board,256> clique{};
    for (Mask row=0;row<256;++row)
        for(int i=0;i<8;++i) if ((row>>i)&1) clique[row] |= Board(row)<<(8*i);
    for (Mask k=start;k<end;++k) {
        const Board wire=front[k&(half-1)] | back[k>>14];
        Board via=0;
        for (int i=0;i<8;++i) via |= clique[(wire>>(8*i))&255];
        via &= ~wire;
        for (int i=0;i<n;++i) {
            Ratio lo{},hi{};
            if (traces[i].solve(wire,via,lo,hi)) {
                std::cout<<i<<' '<<k<<' '<<lo.n<<' '<<lo.d<<' '<<hi.n<<' '<<hi.d<<'\n';
            }
        }
    }
    std::cout<<"done "<<start<<' '<<end<<' '<<n<<'\n';
    return std::cout?0:3;
}
