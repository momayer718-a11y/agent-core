"""Exhaustive first study. No filesystem writes from this module."""
from itertools import permutations
from collections import Counter
from water import (mesh, shortest, trace, inverse, route, deposited, N,
                   Counts, dump, series)


def generate():
    edges, n = mesh(3, 3), 9
    ports = list(permutations(range(n), 2))
    base = inverse(n, edges, ())
    origin = {st: route(edges, (), base, *st) for st in ports}
    groups = {name: Counts() for name in ['all', 'off']}
    lengths = Counter()
    rows = ['wire\ts\tt\tu\tv\tfB\tfA\tpB\tpA\thB\thA']
    for path in shortest(n, edges):
        cable = trace(path)
        lengths[len(cable)] += 1
        mat = inverse(n, edges, cable)
        for s, t in ports:
            f0, h0 = origin[s, t]
            f1, h1 = route(edges, cable, mat, s, t)
            case = []
            for e in cable:
                p0, p1 = deposited(h0[e]), deposited(h1[e])
                r = f0[e], f1[e], p0, p1
                case.append(r)
                record = ''.join(map(str, path)), s, t, *e, *r, series(h0[e]), series(h1[e])
                rows.append('\t'.join(map(str, record)))
            groups['all'].add(case)
            if s not in path and t not in path:
                groups['off'].add(case)
    assert len(rows)-1 == len(ports)*sum(k*v for k, v in lengths.items())
    stats = {k: g.as_dict() for k, g in groups.items()}
    stats['wire_lengths'] = lengths
    stats['no_grains_delta'] = -1
    return {'grid.tsv': '\n'.join(rows)+'\n', 'grid.json': dump(stats)}


if __name__ == '__main__':
    print(generate()['grid.json'], end='')
