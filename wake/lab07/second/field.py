"""Self-contained deterministic field. Paths use physical unit steps."""
from collections import Counter
from itertools import accumulate
from random import Random


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def layout():
    maps = range(101, 105)
    order = [(s, 'O') for s in maps]
    for s in maps:
        arms = list('KMB')
        Random(f'pair/{s}').shuffle(arms)
        order.extend((s, b) for b in arms)
    return order + [(s, 'T') for s in maps]


def sign(x):
    return (x > 0) - (x < 0)


def side(path):
    return sign(sum(sign(x) for x in accumulate(path)))


def stamp(path):
    require(len(path) <= 12 and all(type(x) is int and abs(x) == 1 for x in path),
            'invalid physical path')
    return Counter(accumulate(path))


def value(d, x, grid):
    return (20 - 2 * abs(abs(x) - d) + 3 * min(4, grid[x])
            + min(4, grid[x - 1] + grid[x + 1]))


def readings(d, old, path, delay=0):
    stamp(path)
    grid = stamp(old)
    own = Counter()
    out = []
    for i, x in enumerate(accumulate(path, initial=0)):
        if i:
            grid[x] += 1
            own[x] += 1
        out.append(value(d, x, own if i < delay else grid))
    return out


def setup(slot, prior):
    require(type(slot) is int and 1 <= slot <= 20, 'slot')
    order = layout()
    s, b = order[slot - 1]
    body = ([1, 1, -1, -1] if b == 'O' else [1, -1, -1, 1])[s - 101]
    source, path = None, []
    if b not in 'OB':
        source = order.index((s, 'K' if b == 'T' else 'O')) + 1
        require(source in prior, 'missing source')
        path = prior[source]['path']
        if b == 'M':
            path = [-x for x in path]
    return dict(slot=slot, s=s, b=b, body=body, d=s-97, source=source), path


def reconstruct(slot, commands, prior):
    meta, old = setup(slot, prior)
    require(type(commands) is str and commands.startswith('0')
            and commands.endswith('30') and commands.count('3') == 1
            and set(commands) <= set('0123'), 'sequence')
    p = [meta['body'] * (1 if c == '2' else -1) for c in commands if c in '12']
    ys = readings(meta['d'], old, p)
    clean = readings(meta['d'], [], p)
    return dict(**meta, commands=commands, path=p, readings=ys, x=sum(p),
                end=sign(sum(p)), trace=side(p), harvest=ys[-1],
                turn=next((i + 1 for i in range(1, len(p)) if p[i] != p[i-1]), None),
                gain=ys[-1] - clean[-1], contact=first_diff(ys, clean),
                best=ys[-1] == max(ys))


def first_diff(a, b):
    return next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), None)


def compare(p, q, ys, zs):
    # A stop competes with a move. Divergent landing readings cannot explain it.
    cut = first_diff([*p, 0], [*q, 0])
    n = len(p) if cut is None else cut
    t = first_diff(ys[:n+1], zs[:n+1])
    return dict(signal=t, action=None if cut is None else cut + 1,
                stop=cut is not None and cut == min(len(p), len(q)),
                early=cut is not None and t is None,
                switch=sign(sum(p)) != sign(sum(q)), delta=ys[-1]-zs[-1])
