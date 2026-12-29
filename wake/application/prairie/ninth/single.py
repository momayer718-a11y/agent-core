"""One auxiliary column. Each bit in a domain denotes a separate replay."""
from itertools import product
from collections import Counter
import json


def text(mask, size):
    return format(mask, '0%db' % size)[::-1]


def partitions(size, k):
    """Restricted growth words in lexical order; each cell is a set of rows."""
    def extend(cells, at):
        if at == size:
            if len(cells) == k:
                yield cells
            return
        if len(cells) + size-at > k:
            for i in range(len(cells)):
                yield from extend(cells[:i]+(cells[i] | (1 << at),)+cells[i+1:], at+1)
        if len(cells) < k:
            yield from extend(cells+(1 << at,), at+1)
    yield from extend((1,), 1)


def word(cells, size):
    return ''.join(str(next(i for i, a in enumerate(cells) if a >> r & 1))
                   for r in range(size))


def faces(n):
    size = 1 << n
    return [sum(1 << r for r in range(size) if (r >> i) & 1) for i in range(n)]


def hulls(n):
    size = 1 << n
    whole = (1 << size)-1
    axes = faces(n)
    ans = [0]
    for a in range(1, whole+1):
        h = whole
        for side in axes:
            if not side & a:
                h &= ~side
            if not a & ~side:
                h &= side
        ans.append(h)
    return ans


def cover_sizes(n):
    # Construct cubes independently by enumerating a wildcard or a bit per axis.
    coords = list(product((0, 1), repeat=n))
    boxes = []
    for template in product((0, 1, 2), repeat=n):
        boxes.append(sum(1 << i for i, row in enumerate(coords)
                         if all(t == 2 or t == x for x, t in zip(row, template))))
    best = [0] + [len(coords)]*((1 << len(coords))-1)
    for a in range(len(best)):
        for b in boxes:
            best[a | b] = min(best[a | b], best[a]+1)
    return best


def play(cells, act, hull, whole, serial):
    ys = (whole ^ act, act)
    starts = [hull[a] for a in cells] + [hull[a] for a in ys]
    k = len(cells)
    links = [[k+i for i, a in enumerate(ys) if a & u] for u in cells]
    links += [[i for i, u in enumerate(cells) if u & a] for a in ys]
    old = [whole]*k + [whole if a else 0 for a in ys]
    while True:
        new = old.copy()
        for i in range(k+1, -1, -1):
            support = 0
            for j in links[i]:
                support |= new[j] if serial else old[j]
            new[i] &= starts[i] & support
        if new == old:
            return new
        old = new


def rows():
    for n in (2, 3):
        size = 1 << n
        whole = (1 << size)-1
        hull = hulls(n)
        price = cover_sizes(n)
        slots = [list(partitions(size, k)) for k in range(1, 5)]
        for bits in product('01', repeat=size):
            table = ''.join(bits)
            act = int(table[::-1], 2)
            depends = sum(any(bits[i] != bits[i ^ (1 << j)] for i in range(size))
                          for j in range(n))
            direct = hull[act] & hull[whole ^ act]
            record = dict(n=n, table=table, depends=depends,
                          direct_unknown=direct.bit_count(),
                          boxes=price[act]+price[whole ^ act], by_size=[])
            for variants in slots:
                totals = Counter(total=len(variants), correct=0, partial=0, errors=0,
                                 wrong_rows=0, undecided_rows=0, schedule_diff=0,
                                 ambiguous_on_success=0)
                first = ambiguous = bad = None
                for cells in variants:
                    v = play(cells, act, hull, whole, False)
                    w = play(cells, act, hull, whole, True)
                    missed = ((whole ^ act) & ~v[-2]) | (act & ~v[-1])
                    unknown = v[-2] & v[-1]
                    totals['schedule_diff'] += v != w
                    totals['wrong_rows'] += missed.bit_count()
                    totals['undecided_rows'] += unknown.bit_count()
                    if missed or v != w:
                        if bad is None:
                            bad = [word(cells, size), v, w]
                    if missed:
                        totals['errors'] += 1
                    elif unknown:
                        totals['partial'] += 1
                    else:
                        totals['correct'] += 1
                        if first is None:
                            first = word(cells, size)
                        if sum(a.bit_count() for a in v[:-2]) > size:
                            totals['ambiguous_on_success'] += 1
                            if ambiguous is None:
                                ambiguous = [word(cells, size), v[:-2]]
                record['by_size'].append(dict(totals, first=first,
                                               ambiguous=ambiguous, bad=bad))
            yield record


if __name__ == '__main__':
    for row in rows():
        print(json.dumps(row, separators=(',', ':')))
