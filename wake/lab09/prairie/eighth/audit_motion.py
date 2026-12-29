"""Cross-check action results by returning to the original cell colors."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from math import gcd
from audit import read, numbered, terminal, replacements


def project(x):
    return sum((a!=b)<<i for i,(a,b) in enumerate(zip(x,x[1:]+x[:1])))


def from_words(n,r):
    rule = format(r,'08b')[::-1]
    edges = {x:list(replacements(x,rule)) for x in map(''.join,product('01',repeat=n))}
    assert Counter(y for ys in edges.values() for y in ys) == Counter({x:len(ys) for x,ys in edges.items()})
    components = terminal(edges)
    assert sum(map(len,components)) == 2**n
    levels = set()
    transitions = {}
    for group in components:
        if len(group)==1:
            assert project(next(iter(group))) in (0,2**n-1)
            continue
        k, = {project(x).bit_count() for x in group}
        assert k not in levels
        levels.add(k)
        for x in group:
            row = {(numbered(x)^numbered(y)).bit_length()-1:project(y) for y in edges[x]}
            assert transitions.setdefault(project(x),row) == row
    assert levels == set(range(2,n,2))
    return transitions


def check_lengths():
    rows = iter(read('words.csv')[1:])
    for n in range(5,11):
        a,b = (from_words(n,r) for r in (142,150))
        assert set(a)==set(b)
        for label in ('pattern','count'):
            row = next(rows)
            assert row[:2]==[str(n),label]
            count,m,x,y = map(int,row[2:6])
            sample = list(map(int,row[6].split()))
            assert len(sample)==m
            allowed = lambda v,w: v != w and (label=='pattern' or v.bit_count()!=w.bit_count())
            assert allowed(x,y)
            for i in sample:
                x,y = a[x][i],a[y][i]
                assert allowed(x,y)
            assert m == max(j*(n-2-j) for j in range(1,n-2) if label=='pattern' or j%2==0)
            total = loops = 0
            frontier = set()
            for v,w in combinations(a,2):
                if allowed(v,w):
                    total += 1
                    shared = b[v].keys() & b[w].keys()
                    if shared:
                        assert all(b[b[v][i]][i]==v and b[b[w][i]][i]==w for i in shared)
                        loops += 1
                    frontier.add((v,w))
            assert total==count and list(map(int,row[7:]))==[loops,total-loops]
            # Forward propagation of all possible endpoints, no longest-path recursion.
            for _ in range(m+1):
                assert frontier
                frontier = {tuple(sorted((a[v][i],a[w][i]))) for v,w in frontier
                            for i in a[v].keys() & a[w].keys()}
            assert not frontier
    assert next(rows,None) is None
    print('Full color classes, path witnesses and forward reachability: 12 rows')


def suffixes(n,r,stop=32):
    # Likelihood of a future word from every starting pattern. Group rotations
    # only for this check. Prepending one symbol acts on the left.
    paths = from_words(n,r)
    xs = sorted(paths,key=int.bit_count)
    split = sum(x.bit_count()==2 for x in xs)
    assert all(x.bit_count()==4 for x in xs[split:])
    size = len(xs)
    shifts = [[xs.index(((x<<i)|(x>>(n-i)))%(1<<n)) for x in xs] for i in range(n)]
    idle = [2*n-len(paths[x]) for x in xs]
    pull = [[(j,xs.index(paths[x][i])) for j,x in enumerate(xs) if i in paths[x]]
            for i in range(n)]
    vectors = {tuple([1]*size):1}
    for t in range(stop+1):
        if t==0 or t&(t-1)==0:
            overlap = sum(mult*min(sum(f[:split])*(size-split),sum(f[split:])*split)
                          for f,mult in vectors.items())
            yield t,1-Fraction(overlap,2*split*(size-split)*(2*n)**t)
        if t==stop:
            break
        more = Counter()
        for f,mult in vectors.items():
            for indices in pull+[None]:
                if indices is None:
                    z = [w*b for w,b in zip(f,idle)]
                else:
                    z = [0]*size
                    for j,k in indices:
                        z[j] = f[k]
                if any(z[:split]) and any(z[split:]):
                    g = gcd(*z)
                    v = [w//g for w in z]
                    # Map the first nonzero slot as early as its orbit allows.
                    first = max(v[p[0]] for p in shifts)
                    key = max(tuple(v[j] for j in p) for p in shifts if v[p[0]]==first)
                    more[key] += mult*g
        vectors = more


def check_ticks():
    rows = read('ticks.csv')[1:]
    data = [[str(n),str(r),str(t),str(p)] for n in (5,6) for r in (142,150)
            for t,p in suffixes(n,r)]
    assert [row[:4] for row in rows]==data
    print('Backward observation likelihoods:',len(data),'exact accuracies')


if __name__ == '__main__':
    check_lengths()
    check_ticks()
