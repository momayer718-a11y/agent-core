"""Fourth study. Original grid, fresh connected meshes and two-edge controls."""
from collections import Counter, defaultdict
from fractions import Fraction as R
from random import Random
from itertools import permutations
from water import (mesh, shortest, trace, inverse, route, deposited,
                   flags, N, dump, series, sign, edge)
from lifetime import life, sanity

SEEDS = [710000, 720000, 730000, 740000]
KEYS = ('id', 'draws', 'mask', 'wire', 's', 't', 'off', 'm',
        'primary', 'long', 'water_only', 'risk_edges', 'signL', 'signRisk',
        'DL', 'riskB', 'riskA')
DETAIL = ('fB', 'fA', 'pB', 'pA')


def decimal(x, digits=12):
    # Nearest, with exact halves rounded away from zero. Signs use rationals.
    scaled = abs(x)*10**digits
    n = int(scaled+R(1, 2))
    a, b = divmod(n, 10**digits)
    return ('-' if x < 0 else '')+str(a)+'.'+str(b).zfill(digits)


def line(*args):
    return '\t'.join(map(str, args))+'\n'


def connected(es):
    parent = list(range(16))

    def find(v):
        while v != parent[v]:
            v = parent[v]
        return v

    for u, v in es:
        parent[find(v)] = find(u)
    return len(set(map(find, range(16)))) == 1


def fresh(seed):
    rng = Random(seed)
    all_edges = sorted(mesh(4, 4))
    draws = 0
    while True:
        draws += 1
        es = sorted(rng.sample(all_edges, 18))
        if connected(es):
            break
    mask = sum(1 << i for i, e in enumerate(all_edges) if e in es)
    a, b = sorted(rng.sample(range(16), 2))
    paths = sorted(p for p in shortest(16, es) if p[0] == a and p[-1] == b)
    path = rng.choice(paths)
    s, t = rng.sample(range(16), 2)
    return es, draws, mask, path, s, t


def parallel(a, b):
    # Nodes 0 and 4 are ports, 1-2-3 is the fixed trace.
    es = [(0, 1), (1, 2), (2, 3), (3, 4)]
    n = 5
    for length in [2]*a+[4]*b:
        es.extend(trace([1, *range(n, n+length-1), 3]))
        n += length-1
    return n, sorted(es), (1, 2, 3), 0, 4


def read_segments(n, es, path, s, t, before=None, after=None):
    cable = trace(path)
    if before is None:
        before = inverse(n, es, ())
    if after is None:
        after = inverse(n, es, cable)
    f0, h0 = route(es, (), before, s, t)
    f1, h1 = route(es, cable, after, s, t)
    return tuple(tuple(seq[e] for e in cable) for seq in (f0, f1)) + tuple(
        tuple(deposited(seq[e]) for e in cable) for seq in (h0, h1))


def classify(ps0, ps1):
    floor0, risk0, _ = life(ps0)
    floor1, _, risk1 = life(ps1)
    dl = floor1-floor0-1
    assert dl <= N*max([0]+[a-b for a, b in zip(ps1, ps0)])-1
    return dl, risk0, risk1


def write_row(table, group, name, draws, mask, path, s, t, values,
              detail=False, exact=False):
    m = len(path)-1
    off = s not in path and t not in path
    f0, f1, ps0, ps1 = values
    rows = [flags(*r) for r in zip(*values)]
    counts = {k: sum(int(r[k]) for r in rows) for k in rows[0]}
    prim, long = counts['primary'], counts['long']
    dl, risk0, risk1 = classify(ps0, ps1)
    risk_up = risk1 > risk0
    features = {
        'cases': 1, 'edges': m, 'primary': prim, 'long': long,
        'water_only': counts['water_only'], 'risk_edges': counts['risk'],
        'any_primary': prim > 0, 'all_primary': prim == m,
        'any_long': long > 0, 'all_long': long == m,
        'any_water_only': counts['water_only'] > 0,
        'route_up': dl > 0, 'route_down': dl < 0, 'route_tie': dl == 0,
        'route_risk_up': risk_up, 'up_but_risk': dl > 0 and risk_up,
        'all_primary_down': prim == m and dl < 0,
        'all_primary_up': prim == m and dl > 0,
        'some_primary_down': 0 < prim < m and dl < 0,
        'some_primary_up': 0 < prim < m and dl > 0,
        'up_without_primary': dl > 0 and prim == 0,
        'up_without_long': dl > 0 and long == 0,
    }
    for prefix in (['', 'off_'] if off else ['']):
        for category in ['all', 'single' if m == 1 else 'multi']:
            group[prefix+category].update(features)
    if m == 1:
        assert (dl > 0) == bool(long)
    record = (name, draws, mask, ','.join(map(str, path)), s, t, int(off), m,
              prim, long, counts['water_only'], counts['risk'], sign(dl),
              sign(risk1-risk0), decimal(dl), decimal(risk0), decimal(risk1))
    if detail:
        record += tuple(map(series, values))
    if exact:
        record += (dl, risk0, risk1)
    table.append(line(*record))


def groups():
    return defaultdict(Counter)


def generate(progress=False):
    controls = sanity()
    output = {}
    stats = {'sanity': controls}
    grid = groups()
    rows = [line(*KEYS)]
    es = mesh(3, 3)
    old = inverse(9, es, ())
    for path in shortest(9, es):
        mat = inverse(9, es, trace(path))
        for s, t in permutations(range(9), 2):
            values = read_segments(9, es, path, s, t, old, mat)
            write_row(rows, grid, len(rows), 0, '-', path, s, t, values)
    output['grid_routes.tsv'] = ''.join(rows)
    stats['grid'] = grid
    if progress:
        print('grid', grid['all'], flush=True)
    paired = groups()
    rows = [line(*KEYS, *DETAIL, 'exactDL', 'exactB', 'exactA')]
    for a in range(9):
        for b in range(9):
            args = parallel(a, b)
            values = read_segments(*args)
            assert values[0] == (R(2, 2+2*a+b),)*2
            assert values[1] == (R(4, 4+2*a+b),)*2
            write_row(rows, paired, f'{a},{b}', 0, '-', *args[2:], values, True, True)
    output['parallel.tsv'] = ''.join(rows)
    stats['parallel'] = paired
    if progress:
        print('parallel', paired['all'], flush=True)
    total = groups()
    stats['draws'] = {}
    for start in SEEDS:
        group = groups()
        rows = [line(*KEYS, *DETAIL)]
        attempts = []
        for seed in range(start, start+1024):
            es, draws, mask, path, s, t = fresh(seed)
            attempts.append(draws)
            values = read_segments(16, es, path, s, t)
            write_row(rows, group, seed, draws, mask, path, s, t, values, True)
        output[f'fresh{start}.tsv'] = ''.join(rows)
        for key in group:
            total[key].update(group[key])
        stats[str(start)] = group
        stats['draws'][str(start)] = {'total': sum(attempts), 'max': max(attempts)}
        if progress:
            print(start, group['all'], flush=True)
    stats['fresh'] = total
    output['routes.json'] = dump(stats)
    return output


if __name__ == '__main__':
    print(generate()['routes.json'], end='')
