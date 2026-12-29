"""Test all Boolean readouts in parallel, using one bit per truth table."""
import json
from single import word, partitions, hulls, faces


def constant(size):
    whole = (1 << size)-1
    return [sum(1 << f for f in range(whole+1) if (f & a) in (0, a))
            for a in range(whole+1)]


def neighbourhood(cells, hull, size):
    return tuple(sum(a for a in cells if hull[a] >> i & 1) for i in range(size))


def compose(cells, entire):
    # For a set of surviving rows keep every class touching it.
    return [sum(a for a in cells if a & s) for s in range(entire+1)]


def recorded(n):
    size = 1 << n
    whole = (1 << size)-1
    all_functions = (1 << (whole+1))-1
    mono = constant(size)
    hull = hulls(n)
    direct = []
    for i in range(size):
        match = 0
        for axis in faces(n):
            match |= mono[axis if axis >> i & 1 else axis ^ whole]
        direct.append(match)
    slots = list(partitions(size, 3))
    names = [word(a, size) for a in slots]
    raw = [neighbourhood(a, hull, size) for a in slots]
    cl = [compose(a, whole) for a in slots]
    alone, idle = [], []
    for v in raw:
        succeeds = nothing = all_functions
        for i, s in enumerate(v):
            succeeds &= direct[i] | mono[s]
            nothing &= direct[i] | ~mono[s]
        alone.append(succeeds)
        idle.append(nothing)
    fields = ['full', 'cut', 'needs_link', 'needs_both', 'silent_link']
    counts = [dict.fromkeys(fields, 0) for f in range(whole+1)]
    first = [{} for f in range(whole+1)]
    baseline = all_functions
    for d in direct:
        baseline &= d
    for a, va in enumerate(raw):
        for b in range(a, len(slots)):
            vb = raw[b]
            full = cut = all_functions
            for i, s in enumerate(va):
                t = vb[i]
                cut &= direct[i] | mono[s] | mono[t]
                # Two remaining hidden columns form one bipartite graph.
                # An endpoint survives exactly when it has a surviving partner.
                l, r = s & cl[a][t], t & cl[b][s]
                full &= direct[i] | mono[l] | mono[r]
            if cut & ~full:
                raise ValueError('cut more decisive')
            link = full & ~cut
            for key, bits in zip(fields, (full, cut, link, full & ~(alone[a] | alone[b]),
                                          link & idle[a] & idle[b])):
                bits &= ~baseline
                while bits:
                    f = (bits & -bits).bit_length()-1
                    counts[f][key] += 1
                    if key not in first[f]:
                        first[f][key] = [names[a], names[b]]
                    bits &= bits-1
    total = len(slots)*(len(slots)+1)//2
    for f in range(whole+1):
        if baseline >> f & 1:
            for key in fields[:2]:
                counts[f][key] = total
                first[f][key] = [names[0], names[0]]
        yield dict(n=n, table=format(f, '0%db' % size)[::-1], total=total,
                   **counts[f], first=first[f])


if __name__ == '__main__':
    for n in (2, 3):
        for row in recorded(n):
            print(json.dumps(row, separators=(',', ':')))
