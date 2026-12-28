"""Independent range and local prediction on the full range."""
from counts import graphs, components, save, cycles
from pathlib import Path


def audit():
    with Path('local.txt').open('x') as out:
        print('n components arcs tested alternate_components alternate_winding forbidden', file=out)
        for n in range(4, 12):
            ts = sorted({r.split()[0] for r in Path('first.txt' if n < 10 else 'next.txt').read_text().splitlines()[1:]
                         if len(r.split()[0]) == n})
            nc = edges = tested = alt = wind = bad = 0
            for t in ts:
                cut = {i for i in range(n) if t[i] != t[i-2] or t[i] != t[(i+2) % n]}
                for g in graphs(t):
                    for s in components(g):
                        nc += 1
                        if not cut:
                            alt += 1
                            wind += any(r[-1] for r in cycles(n, g, s))
                        for x in s:
                            for y, k, d in g[x]:
                                if y in s:
                                    edges += 1
                                    if k-n in cut:
                                        tested += 1
                                        bad += (d == 1) == (t[k-n] == '+')
            print(n, nc, edges, tested, alt, wind, bad, file=out)


if __name__ == '__main__':
    save('next.txt', 10, 11)
    audit()
