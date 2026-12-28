"""Read-only replay. Standard library only. Does not import a generator."""
from collections import Counter, defaultdict
from itertools import combinations, product
from math import comb
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent
if not __debug__:
    sys.exit('Assertions must be enabled')

MAIN = 'grade k period still any c0 cp cm cb main weak'


class Rows:
    def __init__(self, name, header):
        self.name = name
        data = (BASE/name).read_bytes().decode('ascii').split('\n')
        assert data[0] == header and data[-1] == ''
        self.lines = iter(data[1:-1])

    def check(self, *items):
        expected = ' '.join(map(str, items))
        saved = next(self.lines, None)
        assert saved == expected, (self.name, saved, expected)

    def finish(self):
        assert next(self.lines, None) is None, self.name


def terrains(n):
    # Remove whole orbits. Report their actual cardinalities.
    pool = set(map(''.join, product('+-', repeat=n))) - {'+'*n, '-'*n}
    for w in sorted(pool):
        if w in pool:
            orbit = {w[-j:]+w[:-j] for j in range(n)}
            pool.difference_update(orbit)
            yield w, len(orbit)
    assert not pool


def options(x):
    # No bit masks. Read literal windows, save signed displacement on EVERY edge.
    n = len(x)
    for i in range(n):
        window = (x*3)[n+i-1:n+i+3]
        if window[1] == window[2]:
            continue
        y = list(x)
        j = (i+1) % n
        y[i], y[j] = y[j], y[i]
        yield ''.join(y), 1 if x[i]=='1' else -1, i, window in ('1100','0011')


def prepare(n, k):
    xs = []
    for places in combinations(range(n), k):
        x = ['0']*n
        for i in places:
            x[i] = '1'
        xs.append(''.join(x))
    assert len(xs) == comb(n,k)
    ix = {x: i for i,x in enumerate(xs)}
    rows = [[(ix[y],d,i,b) for y,d,i,b in options(x)] for x in xs]
    return xs, rows


def moves(word, rows):
    n = len(word)
    g = []
    for row in rows:
        arcs = []
        for v, d, i, b in row:
            if word[i] == ('+' if d==1 else '-'):
                arcs.append((v,d,i))
            if b:
                arcs.append((v,d,n+i))
        g.append(arcs)
    return g


def scc(g, subset):
    # Iterative Tarjan. Edges from a restricted graph may leave the subset.
    rank, low, trail = {}, {}, []
    active = set()
    for start in subset:
        if start in rank:
            continue
        dfs = [(start, iter(g[start]))]
        while dfs:
            u, it = dfs[-1]
            if u not in rank:
                rank[u] = low[u] = len(rank)
                trail.append(u)
                active.add(u)
            arc = next(it, None)
            if arc is not None:
                v = arc[0]
                if v not in subset:
                    continue
                if v not in rank:
                    dfs.append((v, iter(g[v])))
                elif v in active:
                    low[u] = min(low[u],rank[v])
                continue
            if low[u] == rank[u]:
                block = set()
                while True:
                    v = trail.pop()
                    block.add(v)
                    active.remove(v)
                    if v == u:
                        break
                yield block
            dfs.pop()
            if dfs:
                parent = dfs[-1][0]
                low[parent] = min(low[parent],low[u])


def distance(edges, block, direction):
    # Bellman-Ford from one vertex. Early return on a strictly negative return.
    source = next(iter(block))
    dist = {source: 0}
    wave = {source}
    for _ in block:
        improved = set()
        for u in wave:
            for v,d,_ in edges[u]:
                z = dist[u]+direction*d
                if z < dist.get(v,10**9):
                    dist[v] = z
                    improved.add(v)
        if not improved:
            assert len(dist) == len(block)
            return dist
        if dist[source] < 0:
            return None
        wave = improved
    return None


def evaluate(g):
    closed = [0]*4
    possible = still = 0
    tight = {}
    for part in scc(g, range(len(g))):
        if len(part)==1:
            if not g[next(iter(part))]:
                still += 1
                closed[0] += 1
            continue
        inner = {u: [a for a in g[u] if a[0] in part] for u in part}
        mask = 3
        for sign in (1,-1):
            d = distance(inner, part, sign)
            if d is None:
                continue
            # In a strongly connected graph any strict edge lies on a strict cycle.
            strip = {u:[e for e in inner[u] if d[e[0]] == d[u]+sign*e[1]] for u in part}
            mask = 0 if strip == inner else (1 if sign==1 else 2)
            tight.update(strip)
            break
        possible |= mask
        if all(inner[u]==g[u] for u in part):
            closed[mask] += 1
    assert sum(closed)>0
    main = 1 if closed[1]==sum(closed) else -1 if closed[2]==sum(closed) else 0
    if main:
        assert possible == (1 if main==1 else 2)
    return (still, possible, *closed, main), tight


def survives(g, tight, xs, mode, radius=0):
    # On a zero cycle every participating edge is tight. Check recurrence
    # obligations by removing sources of ONE impossible request at a time.
    n = len(xs[0])
    todo = [set(tight)]
    while todo:
        for z in scc(tight, todo.pop()):
            if len(z)<2:
                continue
            common = set(range(2*n))
            requests = defaultdict(set)
            fulfilled = set()
            for u in z:
                x = xs[u]
                inside = {t for v,d,t in tight[u] if v in z}
                common.intersection_update({t for v,d,t in g[u]}-inside)
                for v,d,t in g[u]:
                    if ('A' if t<n else 'B') not in mode:
                        continue
                    i = t%n
                    context = (x*3)[n+i-radius:n+i+2+radius] if radius else d
                    req = (t, None if mode=='AB*' else context)
                    requests[req].add(u)
                    if t in inside:
                        fulfilled.add(req)
            if common:
                continue
            for req in requests:
                if req not in fulfilled:
                    todo.append(z-requests[req])
                    break
            else:
                return True
    return False


def predict(w,k):
    # Count changes of slope without choosing an origin.
    turns = sum(a!=b for a,b in zip(w, w[1:]+w[:1]))
    if 2*min(k,len(w)-k) <= turns:
        return 0, 0
    blocked = {a for a,b in zip(w,w[2:]+w[:2]) if a==b}
    return {frozenset('+'):(1,1), frozenset('-'):(2,-1),
            frozenset():(3,0), frozenset('+-'):(0,0)}[frozenset(blocked)]


def verify_scan(w, k, xs, g, sign, stream, stats):
    # Enumerate product states in cursor-major order. A return with nonzero
    # displacement is detected by inconsistent path sums, not reduced weights.
    n, size = len(w), len(xs)
    look = [{t:(v,d) for v,d,t in choices} for choices in g]
    total = n*n*size
    for da, db in product([1,-1],repeat=2):
        rows = []
        for i,j in product(range(n), repeat=2):
            pa = ((i+da)%n*n+j)*size
            pb = (i*n+(j+db)%n)*size
            for u in range(size):
                a,delta = look[u].get(i,(u,0))
                b,eta = look[u].get(j+n,(u,0))
                rows.append(((pa+a,delta),(pb+b,eta)))
        closed = 0
        for part in scc(rows, range(total)):
            if any(v not in part for u in part for v,d in rows[u]):
                continue
            closed += 1
            q = [next(iter(part))]
            height = {q[0]:0}
            changed = False
            while q and not changed:
                u = q.pop()
                for v,d in rows[u]:
                    if v not in height:
                        height[v] = height[u]+d
                        q.append(v)
                    elif height[v] != height[u]+d:
                        assert (height[u]+d-height[v])%n == 0
                        changed = True
            # Every nonzero cycle projects to an original cycle of the
            # registered sign, already checked on all SCCs of the base graph.
            assert changed and sign != 0
        assert closed==1
        stream.check(w,k,da,db,total,closed,0,0,-1)
        stats.update(scans=1, product_states=total)


def paired(m, data):
    # Specify times of the A attempts independently of the order strings.
    n = 4*m
    tape0 = None
    for flow in (1,0):
        x = '0101'*m
        tapes = [[],[]]
        current = [0]*n
        missing, used = set(), set()
        for time in range(4*n):
            t = time % (2*n)
            if flow:
                role = int(t>=n)
            else:
                # First two, then four A attempts every eight, then final two.
                role = int(2<=t<2*n-3 and (t-5)%8 >= 4 or t==2*n-1)
            at = (4-role+len(tapes[role]))%n
            tapes[role].append(at)
            after = x
            for y,d,i,b in options(x):
                for kind,live in enumerate((d==(1 if i%4!=3 else -1), b)):
                    if not live:
                        continue
                    for r in (1,2,3):
                        key = (r, kind, i, (x*3)[n+i-r:n+i+2+r])
                        missing.add(key)
                        if (kind,i)==(role,at):
                            used.add(key)
                    if (kind,i)==(role,at):
                        current[i] += d
                        after = y
            x = after
        assert x=='0101'*m and current==[flow]*n
        assert all(len(seq)==2*n for seq in tapes)
        if flow:
            tape0 = tapes
        else:
            assert tapes==tape0
            assert {key[0] for key in missing-used} == {3}
    data.check(m,2*n,2*n,1,0,1,1,0)


def main():
    tiny = Rows('first.txt', MAIN)
    large = Rows('next.txt', MAIN)
    local = Rows('local.txt', 'grade k A B AB halo unsplit')
    scans = Rows('scans.txt', 'grade k da db states closed zero trapped example')
    pairs = Rows('pairs.txt','m a b flow still halo1 halo2 halo3')
    total = Counter()
    for n in range(4,14):
        stats = Counter()
        layouts = {k:prepare(n,k) for k in range(1,n)}
        for w,p in terrains(n):
            for k,(xs,raw) in layouts.items():
                g = moves(w,raw)
                result, tight = evaluate(g)
                still, possible, z, plus, minus, both, sign = result
                assert (possible,sign)==predict(w,k), (w,k)
                if sign:
                    assert survives(g,tight,xs,'')
                    abc = [int(not survives(g,tight,xs,m)) for m in ('A','B','AB')]
                    any_b = int(not survives(g,tight,xs,'AB*'))
                    radius = 0
                    if not abc[2]:
                        for radius in range(1,n//2+1):
                            if not survives(g,tight,xs,'AB',radius):
                                break
                        else:
                            raise AssertionError(w)
                    local.check(w,k,*abc,radius,any_b)
                    assert not any(abc[:2])
                    stats['r'+str(radius)] += p
                    stats['unsplit'] += p*any_b
                    if n<=9 or (w=='+++-'*3 and k==6):
                        verify_scan(w,k,xs,g,sign,scans,stats)
                (tiny if n<=11 else large).check(w,k,p,*result,0)
                stats.update(groups=p,rows=1,states=len(xs),labelled=p*len(xs),
                             still=p*bool(still),active_zero=p*(still==possible==0),
                             both=p*(possible==3),main=p*abs(sign))
        assert stats['groups']==(2**n-2)*(n-1)
        assert stats['labelled']==(2**n-2)**2
        total.update(stats)
        print(n,dict(stats),flush=True)
    for m in range(2,33):
        paired(m,pairs)
    for data in tiny,large,local,scans,pairs:
        data.finish()
    print('OK',dict(total),'31 matched pairs')


if __name__ == '__main__':
    main()
