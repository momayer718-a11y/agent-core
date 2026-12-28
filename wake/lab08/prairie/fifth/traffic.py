"""Parallel east then south updates on a periodic square. Cells are row-major bits."""
from functools import cache
from random import Random


@cache
def masks(n):
    full = (1 << (n*n)) - 1
    left = full // ((1 << n) - 1)
    return full, left, full ^ left


def indices(bits):
    while bits:
        low = bits & -bits
        yield low.bit_length() - 1
        bits ^= low


def initial(n, seed):
    k = round(.2*n*n)
    cells = Random(seed).sample(range(n*n), 2*k)
    return tuple(sum(1 << i for i in a) for a in (cells[:k], cells[k:]))


def tick(n, state, gate=0):
    full, left, rest = masks(n)
    e, s = state
    dest = ((e << 1 & rest) | (e >> (n-1) & left)) & ~(e | s | gate)
    e ^= dest | ((dest & rest) >> 1) | ((dest & left) << (n-1))
    wrap = n*n-n
    down = ((s << n & full) | (s >> wrap)) & ~(e | s | gate)
    s ^= down | (down >> n) | ((down << wrap) & full)
    return (e, s), dest.bit_count() + down.bit_count()


def prepare(n, seed):
    state = initial(n, seed)
    for _ in range(2*n):
        state, _ = tick(n, state, 1)
    for t in range(1, 48*n+1):
        state, steps = tick(n, state)
        if not steps:
            return state, t
    return state, 0


def rings(n, state):
    """All directed cycles, even on a moving board. Start each at its minimum."""
    e, s = state
    edges = {i: i+1 if i % n < n-1 else i+1-n for i in indices(e)}
    edges.update((i, (i+n) % (n*n)) for i in indices(s))
    seen = set()
    found = []
    for i in edges:
        if i in seen:
            continue
        path = {}
        while i in edges and i not in seen:
            path[i] = len(path)
            seen.add(i)
            i = edges[i]
        if i in path:
            cycle = list(path)[path[i]:]
            k = cycle.index(min(cycle))
            assert len(cycle) % n == 0
            found.append(cycle[k:]+cycle[:k])
    return sorted(found)


def mixed(state, ring):
    east = sum(state[0] >> i & 1 for i in ring)
    return 0 < east < len(ring)


def candidate(n, seed):
    state, stop = prepare(n, seed)
    if not stop:
        return state, stop, [], 'moving'
    cycles = rings(n, state)
    if len(cycles) != 1:
        return state, stop, [], 'multiple'
    if not mixed(state, cycles[0]):
        return state, stop, [], 'pure'
    return state, stop, cycles[0], 'in'


def cut(state, cells):
    mask = sum(1 << i for i in cells)
    return tuple(x & ~mask for x in state)


def observe(n, state, old, limit):
    """Stop is first zero step. Ring time is -1 if absent even at the end."""
    path = [(state, 0)]
    stop = 0
    for t in range(1, limit+1):
        state, steps = tick(n, state)
        path.append((state, steps))
        if not steps:
            stop = t
            break
    moves = sum(v for _, v in path[limit-95:])
    recovered = int(not stop and moves >= 24*sum(x.bit_count() for x in state))
    assert not state[0] & state[1]
    assert [x.bit_count() for x in state] == [x.bit_count() for x in path[0][0]]
    # A cycle stays in place. Binary search gives the same first hit as a scan.
    lo, hi = -1, len(path)
    first = []
    while hi-lo > 1:
        t = (lo+hi)//2
        st = path[t][0]
        cycle = next((c for c in rings(n, st) if mixed(st, c)), [])
        if cycle:
            first, hi = cycle, t
        else:
            lo = t
    if first:
        info = [hi, path[hi][1], len(first), len(set(first).intersection(old))]
    else:
        info = [-1, 0, 0, 0]
    return [stop, moves, recovered, *info]


def cuts():
    yield 'n seed before status length start arm removed_e stop moves recovered hit steps size shared'.split()
    for n, base in ((24, 51000), (48, 52000)):
        for seed in range(base, base+240):
            state, stop, ring, status = candidate(n, seed)
            row = [n, seed, stop, status]
            if not ring:
                yield row + ['']*11
                continue
            length = len(ring)
            start = Random(seed+90000).randrange(length)
            ordered = ring[start:]+ring[:start]
            k = length//4
            for name, remove in [('arc', ordered[:k]), ('stride', ordered[::4]),
                                 ('draw', Random(seed+100000).sample(ring, k))]:
                after = cut(state, remove)
                east = state[0].bit_count() - after[0].bit_count()
                assert sum(x.bit_count() for x in after) == sum(x.bit_count() for x in state)-k
                yield row + [length, start, name, east, *observe(n, after, ring, 48*n)]


def encode(rows):
    return ''.join(','.join(map(str, row))+'\n' for row in rows).encode('ascii')
