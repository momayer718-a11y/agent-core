"""Challenge a common rotation order beyond the original range."""
from itertools import product
import json
from known import spectrum
from machine import compile_table, replay


def cases():
    yield from product((2, 3), repeat=6)
    for k in range(7, 13):
        for pattern in ((2,), (3,), (2, 5), (5, 2)):
            yield tuple(pattern[i % len(pattern)] for i in range(k))


def run():
    total = half = 0
    for g in cases():
        m = 2 * (sum(g) + len(g))
        row = dict(groups=g, states={})
        for mode in ('all', 'full'):
            values, sample, size, clear = spectrum(g, g, mode, 50_000_000 - total)
            row[mode] = values
            row['states'][mode] = size
            total += size
            if mode == 'all':
                row['words'] = [sample(i) for i in range(m+2)]
            else:
                row['first_full'] = sample(next(i for i, v in enumerate(values) if v))
            clear()
        k = len(g)
        lo = (2*k + 2) // 3
        row['miss_all'] = [p for p, v in enumerate(row['all']) if bool(v) != (lo <= p <= m)]
        row['miss_full'] = row['first_full'].count('T') != k - 1
        w = [s for s in row['words'] if s is not None] + [row['first_full']]
        row['half'] = sum(2*len(s) for s in w)
        half += row['half']
        assert half <= 20_000_000
        for s in w:
            p = s.count('T')
            assert replay(g, g, m+1, p, compile_table(g, g, {p:s})) == s
        print(json.dumps(row, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    run()
