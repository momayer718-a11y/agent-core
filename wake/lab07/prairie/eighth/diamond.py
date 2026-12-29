"""Enumerate the registered four-port networks. All outputs are in memory."""
from itertools import product
from collections import namedtuple

# Indices for the thickness vector in order a b c d x.
A = ((4,), (0, 1), (2, 3))
B = ((0, 2), (1, 3), (0, 4, 3), (1, 4, 2))
CODES = 'LRPQ'  # left, right, left to right, right to left
Trace = namedtuple('Trace', 'states old flow mu')
IMP = float('inf')


def fees(h, r, price=None):
    a, b, c, d, x = (v + z if v else IMP for v, z in zip(h, r))
    if price is not None and h[4]:
        x = price
    return (x, a+b, c+d), (a+c, b+d, a+x+d, b+x+c)


def evolve(H, q, r, initial, old=False, price=None, strip=False):
    seen = {}
    h = initial
    alpha, beta = [], []
    while h not in seen:
        seen[h] = len(seen)
        ca, cb = fees(h, r, price)
        i = ca.index(min(ca)) if old and min(ca) < IMP else -1
        j = cb.index(min(cb)) if min(cb) < IMP else -1
        alpha.append(i)
        beta.append(j)
        u, v = (A[i] if i >= 0 else ()), (B[j] if j >= 0 else ())
        h = tuple(min(H, z - 1 + q*((k in u) + (k in v and not (strip and k == 4))))
                  if z else 0 for k, z in enumerate(h))
    assert len(seen) <= (H+1)**5 and min(beta) >= 0
    return Trace(list(seen), alpha, beta, seen[h])


def encode(values, mu, code):
    seq = ''.join(code[i] if i >= 0 else '-' for i in values)
    return seq[:mu] + '|' + seq[mu:]


def profile(t, r):
    states, mu = t.states, t.mu
    first = next((d for d, j in enumerate(t.flow, 1) if j >= 2), 0)
    # A zero at dawn index d (zero-based) means exhaustion at the end of day d.
    loss = next((d for d, h in enumerate(states) if not h[4]), 0)
    loop = states[mu:]
    if loss:
        kind = 'lost' if first else 'miss'
    else:
        kind = 'mixed' if min(t.flow[mu:]) < 2 else 'only'
        assert max(t.flow[mu:]) >= 2
    lo, hi = min(z[4] for z in loop), max(z[4] for z in loop)
    less = more = False
    ties = 0
    for h in loop:
        cb = fees(h, r)[1]
        ties += cb.count(min(cb)) > 1
        if kind == 'mixed':
            straight = min(cb[:2])
            cross = min(cb[2:])
            less |= cross < straight < cross + hi - h[4]
            more |= cross > straight > cross + lo - h[4]
    return (kind, first, loss, int(all(loop[0][:4])), ties, lo, hi,
            int(less), int(more))


def band(prices, bound):
    return ','.join('inf'+str(p) if p == bound else str(p) for p in prices) or '-'


def fixed_test(H, q, r, h, actual):
    mixed, copy = [], []
    upper = 2*(H+4)
    for k in range(upper+1):
        z = evolve(H, q, r, h, price=k)
        if z.states[-1][4] and min(z.flow[z.mu:]) < 2:
            mixed.append(k)
            if z == actual:
                copy.append(k)
    return band(mixed, upper), band(copy, upper)


def tsv(header, rows):
    return '\t'.join(header.split()) + '\n' + ''.join(
        '\t'.join(map(str, row)) + '\n' for row in rows)


def collect():
    bases, cuts = [], []
    for H, q, *offsets in product(range(2, 9), range(1, 6), *([range(5)]*4)):
        idx = len(bases)+1
        r = tuple(offsets)+(0,)
        pre = evolve(H, q, r, (H,)*5, old=True)
        fail = next((d for d, (i, j) in enumerate(zip(pre.old, pre.flow), 1)
                     if i != 0 or j not in (0, 1)), 0)
        base = (idx, H, q, *offsets, encode(pre.old, pre.mu, 'xst'),
                encode(pre.flow, pre.mu, CODES), fail)
        if fail:
            bases.append(base+(0, 0))
            continue
        phases = pre.states[pre.mu:]
        hits = 0
        for phase, h in enumerate(phases):
            keep = evolve(H, q, r, h, old=True)
            assert keep.mu == 0 and keep.states == phases[phase:]+phases[:phase]
            strip = evolve(H, q, r, h, strip=True)
            clamp = evolve(H, q, r, h, price=H)
            assert profile(strip, r)[2] == profile(clamp, r)[2] == H
            assert all(j == keep.flow[i % len(phases)] for i, j in enumerate(clamp.flow))
            z = evolve(H, q, r, h)
            info = profile(z, r)
            prices = ('.', '.')
            if any(info[-2:]):
                prices = fixed_test(H, q, r, h, z)
                hits += 1
            cuts.append((idx, phase, ''.join(map(str, h)),
                         encode(z.flow, z.mu, CODES), *info, *prices))
        bases.append(base+(len(phases), hits))
    assert len(bases) == 21875
    return {
        'bases.tsv': tsv('id H q a b c d alpha beta fail cuts hits', bases),
        'cuts.tsv': tsv('id phase dawn beta kind first loss all4 ties lo hi less more mixed_at copy_at', cuts)
    }


if __name__ == '__main__':
    for name, body in collect().items():
        print(name, len(body.splitlines())-1, len(body), 'bytes')
