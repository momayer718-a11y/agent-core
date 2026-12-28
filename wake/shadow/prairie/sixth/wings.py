"""Bounds computed on a relaxed one-wing process. Witnesses use full undirected graphs."""
from functools import cache
from itertools import product


@cache
def wiring(m, cross):
    h = 2*m
    edges = []
    for i in range(h):
        peers = [(i//m ^ cross)*m+j for j in range(m) if j != i % m]
        edges.append(sum(1 << j for j in peers+[h]))
    edges.append((1 << h)-1)
    assert len(set(edges)) == len(edges)
    for i, n in enumerate(edges):
        assert not n >> i & 1
        assert all((n >> j & 1) == (v >> i & 1) for j, v in enumerate(edges))
    return tuple(edges)


def step(s, graph, r):
    return sum(1 << i for i, n in enumerate(graph) if (s & n).bit_count() >= r)


def replay(m, r, T, start, commands):
    traces = []
    for c in (0, 1):
        graph = wiring(m, c)
        s = start
        path = []
        for tick in range(T+1):
            if tick:
                s = step(s, graph, r)
            for i, bit in commands.get(tick, ()):
                s = (s & ~(1 << i)) | (bit << i)
            path.append(s)
        traces.append(path)
    return traces


def controls(m, r, T):
    start = (1 << (r+1))-1
    a = [(0, 0)]
    b = [(0, 1)]
    tests = dict(normal={}, drop={0: a}, restore={0: a+b}, other={0: a+[(m, 1)]},
                 peer={0: a+[(r+1, 1)]}, block={T: a}, sham={T: [(1, 0)]}, bypass={T: b})
    for t in range(1, T):
        tests[f'off{t}'] = {t: a}
        tests[f'on{t}'] = {t: b}
        tests[f'hold{t}'] = {j: a for j in range(t, T)}
    paths = {name: [''.join(str(s & 1) for s in tr)
                    for tr in replay(m, r, T, 0 if name == 'bypass' else start, commands)]
             for name, commands in tests.items()}
    expected = dict(normal=1, drop=0, restore=1, other=0, block=0, sham=1)
    expected.update({f'off{t}': 1 for t in range(1, T)})
    calls = [all(int(paths[k][c][-1]) == v for k, v in expected.items()) for c in range(2)]
    return dict(calls=calls, paths=paths)


# Work in the moving frame of the first wing. At each transition we
# give the other wing arbitrary influence on the hub unless A alone
# forces the hub on. Ignoring the identity of x only widens the bound.
@cache
def relaxed(m, r, s, z, b, cuts):
    outputs = set()
    for h in (0, 1):
        if cuts and h > z:
            continue
        rem = b - abs(h-z)
        if rem < 0:
            continue
        for n in range(max(0, s-rem), (s if cuts else min(m, s+rem))+1):
            size = 0 if n+h < r else m if n+h > r else m-n
            outputs.add((size, 1))
            if n < r:
                outputs.add((size, 0))
    return sorted(outputs)


def lower(m, r, T, mode):
    # With no edits exact parity gives 1. Above that, seek the first
    # budget at which this relaxation cannot certify agreement.
    start = {(m, 1)} if mode == 'cut' else set().union(*(
        relaxed(m, r, s, z, 0, False) for s in range(m+1) for z in (0, 1)))
    record, edges = [], 0
    for b in range(1, m+2):
        ambiguous = []
        for initial in sorted(start):
            states = {(initial, False)}
            for _ in range(T-1):
                nxt = set()
                for (s, z), spent in states:
                    for k in ([0, b] if mode == 'once' and not spent else [0] if spent else [b]):
                        for out in relaxed(m, r, s, z, k, mode == 'cut'):
                            edges += 1
                            nxt.add((out, spent or (mode == 'once' and k > 0)))
                states = nxt
            if {s for (s, z), flag in states} not in ({0}, {m}):
                ambiguous.append(initial)
        record.append(ambiguous)
        if ambiguous:
            return dict(b=b, relaxed=record, transitions=edges)
    raise AssertionError('no bound')


def trials(m, r, T, mode, b):
    # Candidate physical interventions at the lower bound. They must
    # actually split the measured output or the certificate fails.
    seed = (1 << (r+1))-1
    yield seed, {T-1: [(j, 0) for j in range(1, b+1)]}
    if mode == 'cut':
        return
    for z in (1, 0):
        start = (z << (2*m)) | (((1 << m)-1) << m) | ((1 << (r-z))-1)
        for value in (1, 0):
            state = start
            edits = {}
            for t in range(1, T):
                state = step(state, wiring(m, 0), r)
                pool = [j for j in range(1, m) if state >> j & 1 != value]
                edits[t] = [(j, value) for j in pool[:b]]
                for j, v in edits[t]:
                    state ^= 1 << j
                if mode == 'once':
                    break
            yield start, edits


def certificate(m, r, T, mode):
    bound = lower(m, r, T, mode)
    for i, (start, edits) in enumerate(trials(m, r, T, mode, bound['b']), 1):
        traces = replay(m, r, T, start, edits)
        if (traces[0][-1] ^ traces[1][-1]) & 1:
            assert max(map(len, edits.values())) == bound['b']
            return dict(**bound, start=start, edits=edits, traces=traces, tries=i)
    raise AssertionError((m, r, T, mode, bound))


def exhaustive():
    # m=7, r=5. Use explicit sets of neighbors and no trajectory compression.
    m, r = 7, 5
    indices = range(15)
    commands = [(32767, 0)]+[(32767 ^ (1 << i), v << i) for i in indices for v in (0, 1)]
    votes = []
    for cross in (0, 1):
        graph = [set(range(14)) if i == 14 else {14} |
                 {j for j in range(14) if i % 7 != j % 7 and (i//7 != j//7) == bool(cross)}
                 for i in indices]
        first, last = [], []
        for seed in range(32768):
            active = {i for i in indices if seed >> i & 1}
            on = [int(len(neighbors & active) >= r) for neighbors in graph]
            first.append(sum(val << i for i, val in enumerate(on)))
            last.append(on[0])
        votes.append((first, last))
    (a, f), (b, g) = votes
    counts = [[0]*4 for _ in commands]
    for seed in range(32768):
        for j, (keep, set_to) in enumerate(commands):
            counts[j][2*f[(a[seed] & keep) | set_to]+g[(b[seed] & keep) | set_to]] += 1
    return counts


MODES = ('cut', 'multi', 'once')


def collect():
    rows = []
    for m in range(6, 19):
        for r in range(1, m-1):
            d = 2*r-m-2
            if d < -1:
                continue
            for T in range(2, 11, 2):
                rows.append(dict(m=m, r=r, d=d, T=T, controls=controls(m, r, T),
                                 **{mode: certificate(m, r, T, mode) for mode in MODES}))
    counts = exhaustive()
    stats = dict(transitions=sum(row[k]['transitions'] for row in rows for k in MODES),
                 runs=2*sum(len(row['controls']['paths'])+sum(row[k]['tries'] for k in MODES)
                            for row in rows), labelled=[sum(col) for col in zip(*counts)])
    for group in (-1, 0, 1):
        part = [w for w in rows if min(w['d'], 1) == group]
        stats[str(group)] = dict(pairs=len(part),
                                false_yes=sum(w['controls']['calls'][1] for w in part),
                                false_no=sum(not w['controls']['calls'][0] for w in part),
                                split=sum(any(p[0][-1] != p[1][-1]
                                              for p in w['controls']['paths'].values()) for w in part))
    return dict(summary=stats, labelled_by_command=counts, rows=rows)
