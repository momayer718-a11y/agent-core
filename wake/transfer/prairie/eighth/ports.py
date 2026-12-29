"""Full unit network. Use the graph Laplacian directly, with current inputs."""
from collections import Counter
from fractions import Fraction as F
from math import gcd

# Frozen wiring of the selected example, separately checked against the search.
LEFT = ((2, (3, 7, 8)), (3, (8, 7, 3)))
RIGHT = ((3, (4, 5, 9)), (2, (9, 5, 4)))
LIMIT = F(773, 868)


def wiring():
    # Ports 0 and 1, joining point 2. Each branch is expanded level by level.
    edges = [(0, 2), (2, 1)]
    for root, spec in enumerate((LEFT, RIGHT)):
        for copies, levels in spec:
            for _ in range(copies):
                frontier = [root]
                for degree in (1,) + levels:
                    new = []
                    for a in frontier:
                        for _ in range(degree):
                            b = len(edges)+1
                            edges.append((a, b))
                            new.append(b)
                    frontier = new
    return edges


def laplacian(edges, u):
    out = [0]*len(u)
    for a, b in edges:
        d = u[a]-u[b]
        out[a] += d
        out[b] -= d
    return out


def moment_certificate(edges):
    # If the powers close, higher port samples follow by invariance of the span.
    rows = ['sign,power,left,right,independent']
    for sign in (1, -1):
        u = [1, sign]+[0]*(len(edges)-1)
        basis = []
        for j in range(20):
            assert u[0] == sign*u[1]
            r = u[:]
            for pivot, v in basis:
                if r[pivot]:
                    a, b = v[pivot], r[pivot]
                    r = [a*x-b*y for x, y in zip(r, v)]
                    scale = gcd(*r) or 1
                    r = [x//scale for x in r]
            rows.append(f'{sign},{j},{u[0]},{u[1]},{int(any(r))}')
            if not any(r):
                break
            basis.append((next(i for i, x in enumerate(r) if x), r))
            u = laplacian(edges, u)
        else:
            raise ArithmeticError('no closed span within 20 powers')
    return '\n'.join(rows)+'\n'


def dot(u, v):
    return sum(x*y for x, y in zip(u, v))


def solve(edges, port):
    # Exact conjugate gradients for (I+L)v=e_port; no grounding of the far port.
    n = len(edges)+1
    v = [F(0)]*n
    r = [F(i == port) for i in range(n)]
    p = r[:]
    for steps in range(1, 31):
        h = [a+b for a, b in zip(p, laplacian(edges, p))]
        alpha = dot(r, r)/dot(p, h)
        v = [a+alpha*b for a, b in zip(v, p)]
        nxt = [a-alpha*b for a, b in zip(r, h)]
        if not any(nxt):
            break
        beta = dot(nxt, nxt)/dot(r, r)
        p = [a+beta*b for a, b in zip(nxt, p)]
        r = nxt
    else:
        raise ArithmeticError('nonzero residual at cap')
    # Normalize to unit voltage. Recheck node currents by individual adjacency lists.
    total = 1/v[port]
    v = [u*total for u in v]
    neighbors = [[] for _ in v]
    for a, b in edges:
        neighbors[a].append(b)
        neighbors[b].append(a)
    for i, u in enumerate(v):
        assert u + sum(u-v[j] for j in neighbors[i]) == (total if i == port else 0)
    assert v[port] == 1 and min(v) > 0 and sum(v) == total
    return steps, total, v


def tables():
    edges = wiring()
    assert len(edges) == 2172
    moments = moment_certificate(edges)
    summary = ['port,steps,input,far_voltage,bridge_max,peak,above_limit,peak_edges']
    distribution = ['port,current,count']
    for port, name in enumerate('AB'):
        steps, total, v = solve(edges, port)
        currents = [abs(v[a]-v[b]) for a, b in edges]
        peak = max(currents)
        crossing = sum(i > LIMIT for i in currents)
        peaks = '|'.join(f'{a}-{b}' for (a, b), i in zip(edges, currents) if i == peak)
        row = [name, steps, total, v[1-port], max(currents[:2]), peak, crossing, peaks]
        summary.append(','.join(map(str, row)))
        for value, count in sorted(Counter(currents).items(), reverse=True):
            distribution.append(f'{name},{value},{count}')
    return moments, '\n'.join(summary)+'\n', '\n'.join(distribution)+'\n'


if __name__ == '__main__':
    from pathlib import Path
    for name, data in zip(('moments', 'ports', 'currents'), tables()):
        Path(name+'.csv').write_text(data)
