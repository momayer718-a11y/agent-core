"""Two forward cursors. Prefix merging preserves all suffix options."""
from pathlib import Path
from itertools import product
from counts import graphs
from opening import word


def classify(t, g, x, a0, b0, laps):
    n = len(t)
    limit = laps*n
    root = (x, 0, 0, 0, 0)
    layer = {root: ''}
    size = 1
    for m in range(2*limit):
        nxt = {}
        for (z, i, a, b, w), path in layer.items():
            for who, pos, cursor in [('A', i, a0), ('B', m-i, b0)]:
                if pos == limit:
                    continue
                edge = (cursor+pos) % n
                slot = (n if who == 'B' else 0) + edge
                y, d = next(((y,d) for y,j,d in g[z] if j == slot), (z,0))
                add = (1 << (4*edge)) if d else 0
                key = (y, i+(who == 'A'), a+(add if who == 'A' else 0),
                       b+(add if who == 'B' else 0), w+(d if edge == 0 else 0))
                nxt.setdefault(key, path+who)
        layer = nxt
        size += len(layer)
    seen, flags, witness = {}, [0]*4, {}

    def total(u):
        return sum(int(c, 16) for c in f'{u:x}')

    for (z, _, a, b, w), path in layer.items():
        for r in ([0,1,2] if z == x else [3]):
            key = r, z, a if r & 1 else total(a), b if r & 2 else total(b)
            pool = seen.setdefault(key, {})
            for v, other in pool.items():
                if v != w:
                    bit = 2 if v*w == 0 else 4 if v*w < 0 else 8
                    flags[r] |= bit | 1
                    witness.setdefault((r,bit),(v,other,w,path))
            pool[w] = path
    return size, flags, witness


def collect(f, h):
    n = 4
    print('terrain start A0 B0 laps states totals A B open', file=f)
    print('terrain start A0 B0 laps log kind cut0 path0 cut1 path1', file=h)
    done = set()
    for t in map(''.join, product('+-',repeat=n)):
        if len(set(t)) < 2:
            continue
        gs = graphs(t)
        for x, a0, b0, laps in product(range(1,2**n-1), range(n), range(n), (1,2)):
            prefix = t, word(x,n), a0, b0, laps
            size, flags, witness = classify(t, gs[x.bit_count()], x, a0, b0, laps)
            print(*prefix, size, *flags, file=f)
            for (r,bit), info in witness.items():
                key = laps, r, bit
                if key not in done:
                    print(*prefix,r,bit,*info,file=h)
                    done.add(key)


if __name__ == '__main__':
    with Path('scan.txt').open('x') as f, Path('examples.txt').open('x') as h:
        collect(f, h)
