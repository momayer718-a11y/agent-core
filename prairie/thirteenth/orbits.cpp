// Enumerate connected graphs and compare two notions of indistinguishability.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <numeric>
#include <string>
#include <unordered_map>
#include <vector>
using namespace std;

using U = uint64_t;
constexpr int MAXN = 9;
using Vec = array<int,MAXN>;
using Wide = array<U,MAXN>;
using Map = unordered_map<U,int>;
constexpr U one = 1;
U fact(int n) { return n < 2 ? 1 : n*fact(n-1); }
U choose(int n,int k) { return fact(n)/fact(n-k)/fact(k); }
U labeled(int n) {
    U connected = one << (n*(n-1)/2);
    for (int k=1; k<n; ++k)
        connected -= choose(n-1,k-1)*labeled(k)*(one<<((n-k)*(n-k-1)/2));
    return connected;
}

struct Graph {
    int n;
    Vec adj{};
    Graph(int count, U label):n(count) {
        for(int i=0; i<n; ++i) for(int k=i+1; k<n; ++k) {
            if(label&1) add(i,k);
            label >>= 1;
        }
        assert(!label);
    }
    void add(int i,int k) { adj[i]|=1<<k; adj[k]|=1<<i; }

    // Split only existing classes. For wheel dynamics, internal edges do not matter.
    Vec refine(int root) const {
        Vec c{}, p{};
        iota(p.begin(),p.end(),0);
        if (root >= 0) c[root]=1;
        int cells = root < 0 ? 1 : 2;
        while(cells < n) {
            Wide keys{};
            for(int i=0; i<n; ++i) {
                U key = U(c[i]) << (4*cells);
                for(int w=adj[i]; w; w&=w-1) {
                    int k=__builtin_ctz(unsigned(w));
                    if(root<0 || c[i]!=c[k]) key += one << (4*(cells-1-c[k]));
                }
                keys[i]=key;
            }
            sort(p.begin(),p.begin()+n,[&](int i,int k){return keys[i]<keys[k];});
            int cls=0;
            for(int i=0; i<n; ++i) {
                if(i && keys[p[i]] != keys[p[i-1]]) ++cls;
                c[p[i]]=cls;
            }
            if(cls+1==cells) break;
            cells=cls+1;
        }
        return c;
    }

    // Fixed order of classes, with all within-class labelings examined.
    pair<U,int> canonical() const {
        Vec color=refine(-1), p{}, end{};
        iota(p.begin(),p.end(),0);
        sort(p.begin(),p.begin()+n,[&](int i,int k){
            return color[i]!=color[k] ? color[i]<color[k] : i<k;
        });
        int groups=0;
        Vec start{};
        for(int h=0; h<n;) {
            int e=h+1;
            while(e<n && color[p[e]]==color[p[h]]) ++e;
            if(e>h+1) {
                start[groups]=h;
                end[groups++]=e;
            }
            h=e;
        }
        U best=~U(0);
        int aut=0;
        while(true) {
            U id=0;
            for(int i=n-2; i>=0; --i) for(int k=n-1; k>i; --k)
                id=(id<<1)|((adj[p[i]]>>p[k])&1);
            if(id<best) { best=id; aut=0; }
            if(id==best) ++aut;
            int cell=0;
            while(cell<groups && !next_permutation(p.begin()+start[cell],p.begin()+end[cell])) ++cell;
            if(cell==groups) break;
        }
        assert(aut>0 && fact(n)%aut==0);
        return {best,aut};
    }

    array<U,3> root_profile(int a) const {
        // Accumulate equalities through the n first powers of nI-L.
        Vec cls=refine(a), same{};
        Wide y{};
        y[a]=1;
        same.fill((1<<n)-1);
        for(int step=0; step<n; ++step) {
            Wide z{};
            for(int i=0; i<n; ++i) {
                for(int k=i+1; k<n; ++k) if(y[i]!=y[k]) same[i]&=~(1<<k);
                z[i]=(n-__builtin_popcount(unsigned(adj[i])))*y[i];
                for(int w=adj[i]; w; w&=w-1) z[i]+=y[__builtin_ctz(unsigned(w))];
            }
            y=z;
        }
        U eq=0, exception=0;
        int bit=0;
        for(int i=0; i<n; ++i) for(int k=i+1; k<n; ++k, ++bit) {
            bool tied=(same[i]>>k)&1;
            if(cls[i]==cls[k]) assert(tied);
            if(!tied) continue;
            eq|=one<<bit;
            if(cls[i]!=cls[k]) exception|=one<<bit;
        }
        U encoded=0;
        for(int i=0;i<n;++i) encoded=10*encoded+cls[i];
        return {eq,exception,encoded};
    }
};

int main(int argc, char** argv) {
    if(argc!=2) return 2;
    string dir=argv[1];
    ofstream out(dir+"/orbits.csv"), open(dir+"/candidates.csv");
    out<<"n,graphs,labeled,roots,tied_pairs,protected_pairs,exception_pairs,graphs_with_exception,roots_with_exception,recorded_roots\n";
    open<<"n,mask,root,same_bits,unprotected_bits,classes\n";
    Map prev={{0,1}};
    for(int n=2;n<=MAXN;++n) {
        Map next;
        for(auto item:prev) {
            Graph sub(n-1,item.first);
            for(int attachment=1; attachment<(1<<(n-1)); ++attachment) {
                Graph g=sub;
                g.n=n;
                for(int i=0;i<n-1;++i) if((attachment>>i)&1) g.add(i,n-1);
                auto obj=g.canonical();
                auto added=next.insert(obj);
                assert(added.first->second==obj.second);
            }
        }
        U weight=0;
        vector<U> ids;
        for(auto v:next) {weight+=fact(n)/v.second; ids.push_back(v.first);}
        assert(weight==labeled(n));
        sort(ids.begin(),ids.end());
        U total=0, unguarded=0, roots=0, graphs=0, kept=0;
        if(n>=6) for(U id:ids) {
            Graph g(n,id);
            assert(g.canonical()==make_pair(id,next.at(id)));
            bool hit=false;
            for(int a=0;a<n;++a) {
                auto [all,some,classes]=g.root_profile(a);
                total+=__builtin_popcountll(all);
                unguarded+=__builtin_popcountll(some);
                if(!some) continue;
                ++roots; hit=true;
                if(roots<=2048) {
                    ++kept;
                    open<<n<<','<<id<<','<<a<<','<<all<<','<<some<<','<<classes<<'\n';
                }
            }
            graphs+=hit;
        }
        if(n>=6) out<<n<<','<<ids.size()<<','<<weight<<','<<n*ids.size()<<','<<total<<','
                     <<total-unguarded<<','<<unguarded<<','<<graphs<<','<<roots<<','<<kept<<'\n';
        out.flush(); open.flush();
        cerr<<n<<" wheels, "<<ids.size()<<" graphs, "<<weight<<" labeled, "<<roots<<" candidate roots\n";
        assert(out.good() && open.good());
        prev.swap(next);
    }
}
