"""Local births. Instruction low bit requests XOR, high bits select successor."""
from random import Random
from pathlib import Path
from functools import cache

N = 64
SEEDS = range(31000, 31024)
ARMS = ('copy', 'reset')


def water(r):
    return r.getrandbits(1) ^ r.getrandbits(1)


def draws(r):
    # bits 0 direction, 1 collision at this site, 2:4 reset,
    # 4:8 mutation lottery, 8:10 locus, 10 mutation type.
    return [(r.getrandbits(11), r.randrange(1, 4)) for _ in range(N)]


def tick(ring, target, noise, reset, counts, phase):
    live, incoming = [], [None] * N
    for i, (g, s, b, e) in enumerate(ring):
        op = g[s]
        use = op & 1
        s = op >> 1
        if use:
            b = target
        hit = int(b == target)
        gain = 8 * hit - 4 - 2 * use
        counts[phase] += use
        counts[4 + phase] += hit
        counts[8 + phase] += gain
        e = max(0, e + gain)
        if e >= 48:
            e -= 48
            counts[12] += 1
            x, delta = noise[i]
            j = (i + (1 if x & 1 else -1)) % N
            kid = g
            if not x & 240:
                k = (x >> 8) & 3
                val = (g[k] + 2 * delta) % 8 if x & 1024 else g[k] ^ 1
                kid = g[:k] + (val,) + g[k+1:]
            if incoming[j] is None or noise[j][0] & 2:
                incoming[j] = (kid, (x >> 2) & 3 if reset else s, b, 0)
        live.append((g, s, b, e))
    counts[13] += N - incoming.count(None)
    return [k or p for k, p in zip(incoming, live)]


@cache
def pattern(g, s):
    out = ''
    for _ in range(8):
        out += str(g[s] & 1)
        s = g[s] >> 1
    return out


def snapshot(ring):
    bins = [0] * 5
    codes = []
    for g, s, b, e in ring:
        p = pattern(g, s)
        bins[('10001000', '11111111', '00000000').index(p)
             if p in ('10001000', '11111111', '00000000')
             else 3 if p in ('01000100', '00100010', '00010001') else 4] += 1
        codes.append(''.join(map(str, g)) + f'{s}{b}{e:02}')
    return bins + [' '.join(codes)]


def fields(seed):
    for mode in ('period', 'random'):
        r = Random(41000 + seed % 100)
        stream = []
        for t in range(1024):
            if t == 0 or (t % 4 == 0 if mode == 'period' else r.randrange(4) == 0):
                target = water(r)
            stream.append(target)
        yield mode, stream


def assay(ring, stream):
    @cache
    def score(g, s, b):
        uses = hits = 0
        for y in stream:
            op = g[s]
            if op & 1:
                uses += 1
                b = y
            hits += b == y
            s = op >> 1
        return uses, hits
    for name in ('native', 'early', 'always', 'never'):
        uses = hits = 0
        for g, s, b, _ in ring:
            if name == 'early':
                s = g[s] >> 1
            elif name in ('always', 'never'):
                g = (int(name == 'always'),) * 4
            u, h = score(g, s, b)
            uses += u
            hits += h
        yield [name, uses, hits, 8 * hits - 4 * N * len(stream) - 2 * uses]
    score.cache_clear()


def generate():
    snaps = ['seed,arm,t,aligned,always,never,shifted,other,ring']
    blocks = ['seed,arm,t,u0,u1,u2,u3,h0,h1,h2,h3,g0,g1,g2,g3,attempts,replaced']
    tests = ['seed,arm,field,mode,uses,hits,gain']
    def add(rows, *items):
        rows.append(','.join(map(str, items)))
    for seed in SEEDS:
        r = Random(seed)
        initial = [(tuple(r.randrange(8) for _ in range(4)), r.randrange(4),
                    r.randrange(2), 0) for _ in range(N)]
        rings = [initial, initial]
        for arm in ARMS:
            add(snaps, seed, arm, 0, *snapshot(initial))
        for start in range(0, 4096, 256):
            stats = [[0] * 14 for _ in ARMS]
            for t in range(start, start + 256):
                if t % 4 == 0:
                    target = water(r)
                noise = draws(r)
                for a in (0, 1):
                    rings[a] = tick(rings[a], target, noise, a, stats[a], t % 4)
            for a, arm in enumerate(ARMS):
                add(snaps, seed, arm, t+1, *snapshot(rings[a]))
                add(blocks, seed, arm, t+1, *stats[a])
        for mode, stream in fields(seed):
            for arm, ring in zip(ARMS, rings):
                for row in assay(ring, stream):
                    add(tests, seed, arm, mode, *row)
    return {name + '.csv': ('\n'.join(rows) + '\n').encode()
            for name, rows in zip(('snapshots', 'blocks', 'tests'), (snaps, blocks, tests))}


if __name__ == '__main__':
    for name, data in generate().items():
        with Path(__file__).with_name(name).open('xb') as f:
            f.write(data)
