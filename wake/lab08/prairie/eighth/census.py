"""Enumerate the registered point tables and all static subworlds."""
from collections import Counter
from itertools import product
from functools import cache


def table(rows):
    return ''.join(','.join(map(str, row)) + '\n' for row in rows)


def walk(d, gains, x, kept):
    path = []
    seen = {}
    while x and x not in seen:
        seen[x] = len(path)
        path.append(x)
        s = gains[x-1] if x <= len(gains) and kept & (1 << (x-1)) else 0
        x = x + s if s else max(0, x-d)
    cut = seen.get(x, len(path))
    return tuple(path[:cut]), tuple(path[cut:])


def bits(mask):
    while mask:
        yield mask & -mask
        mask &= mask-1


def subsets(mask):
    z = mask
    while True:
        yield z
        if not z:
            break
        z = (z-1) & mask


def pack(groups):
    # Attainable unions, valued by the most groups producing each union.
    ways = {0: 0}
    for group in groups:
        for used, count in list(ways.items()):
            if not (used & group):
                ways[used | group] = max(count+1, ways.get(used | group, 0))
    return max(ways.values())


def scores(full, alive):
    strong = set()
    k = full.bit_count()
    # Every strict superset has already been considered, including dead ones.
    for z in subsets(full):
        if z not in alive:
            k = min(k, (full ^ z).bit_count())
        elif all((z | b) in strong for b in bits(full ^ z)):
            strong.add(z)
    # Dropping a nonminimal group cannot impair disjoint packing.
    def score(family):
        return pack([z for z in family if all((z ^ b) not in family for b in bits(z))])
    return k, score(alive), score(strong)


def census():
    counts, exits, examples = Counter(), Counter(), {}

    for d in (2, 3, 4):
        n = 8

        @cache
        def live(t):
            return bool(walk(d, t, n, 255)[1])

        for g in product(range(d), repeat=n):
            full = sum(1 << i for i, s in enumerate(g) if s)
            masks = list(subsets(full))
            alive = {z for z in masks if live(tuple(s if z >> i & 1 else 0
                                                  for i, s in enumerate(g)))}
            assert all(z.bit_count() > 1 for z in alive)
            k, w, b = scores(full, alive)
            counts[d, k, w, b] += 1
            if not k:
                continue
            prefix, loop = walk(d, g, n, full)
            crew = sum(1 << (x-1) for x in loop if x <= n and g[x-1])
            assert crew.bit_count() >= 2 and not walk(d, g, 0, full)[1]
            rest = full ^ crew
            reset = int(rest in alive)
            phases = {int(bool(walk(d, g, x, rest)[1])) for x in loop}
            phase = 'mixed' if len(phases) > 1 else str(phases.pop())
            exits[d, k, reset, phase] += 1
            flags = {'W>K': w > k, 'W<K': w < k, 'B>K': b > k, 'B<K': b < k,
                     'W>B': w > b, 'W<B': w < b, 'W2K1': w >= 2 and k == 1,
                     'K2W1': k >= 2 and w == 1}
            if str(reset) != phase:
                flags[f'reset{reset}_phase{phase}'] = True
            for tag, holds in flags.items():
                if holds and tag not in examples:
                    def word(seq):
                        return ' '.join(map(str, seq))
                    examples[tag] = (d, ''.join(map(str, g)), k, w, b, word(prefix),
                                     word(loop), word(i.bit_length() for i in bits(crew)),
                                     reset, phase)
        assert live.cache_info().currsize == d**n
        live.cache_clear()
    return {
        'counts.csv': 'd,K,W,B,tables\n' + table((*r, c) for r, c in sorted(counts.items())),
        'exits.csv': 'd,K,reset,phase,tables\n' + table((*r, c) for r, c in sorted(exits.items())),
        'first.csv': 'case,d,gains,K,W,B,prefix,loop,crew,reset,phase\n' +
                     table((tag, *v) for tag, v in sorted(examples.items()))
    }


if __name__ == '__main__':
    for name, content in census().items():
        print(name)
        print(content, end='')
