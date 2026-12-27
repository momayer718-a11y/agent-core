// Exact enumeration of all simple undirected graphs on the fixed eight sockets.
// Standard input: anonymous job masks and their relation (= or <), never absolute scores.
#include <array>
#include <cstdint>
#include <iostream>
#include <vector>

using Board = std::uint64_t;
using Mask = std::uint32_t;
constexpr Mask size = 1u<<28;
constexpr Mask half = 1u<<14;

static Board links(Mask mask, bool symmetric) {
    Board out=0;
    for (int i=0,k=0; i<8; ++i) {
        for (int j=i+1; j<8; ++j,++k) {
            if ((mask>>k)&1) {
                out |= Board(1)<<(8*i+j);
                if (symmetric) out |= Board(1)<<(8*j+i);
            }
        }
    }
    return out;
}

struct Ratio {
    int n,d;
    bool operator<(const Ratio &q) const { return n*q.d < q.n*d; }
};

struct Rule {
    Board first,second;
    bool equal;
    int diff(Board x) const {
        return __builtin_popcountll(x&second)-__builtin_popcountll(x&first);
    }
};

struct Trace {
    std::vector<Rule> rows;
    bool read() {
        int n;
        if (!(std::cin>>n) || n<1 || n>144) return false;
        for(int i=0; i<n; ++i) {
            Mask a,b;
            int e;
            if (!(std::cin>>a>>b>>e) || a>=size || b>=size || (e!=0 && e!=1)) return false;
            rows.push_back({links(a,false),links(b,false),e==1});
        }
        return true;
    }

    bool solve(Board wire, Board via, Ratio &lo, Ratio &hi) const {
        lo={1,1};
        hi={1,0}; // positive infinity
        bool point=false;
        for (const Rule &row: rows) {
            const int a=row.diff(wire);
            const int b=row.diff(via);
            if (point) {
                const int v=a*lo.n+b*lo.d;
                if (row.equal ? v!=0 : v<=0) return false;
            } else if (!a) {
                if (row.equal ? b!=0 : b<=0) return false;
            } else {
                const Ratio bound = a>0 ? Ratio{-b,a} : Ratio{b,-a};
                if (row.equal) {
                    if (!(lo<bound && bound<hi)) return false;
                    lo=hi=bound;
                    point=true;
                } else {
                    if (a>0 && lo<bound) lo=bound;
                    if (a<0 && bound<hi) hi=bound;
                    if (!(lo<hi)) return false;
                }
            }
        }
        return true;
    }
};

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
