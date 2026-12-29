"""Can a fixed set of columns be imprinted with every binary response?"""
from single import partitions, word, hulls
from pair import compose, neighbourhood
import json


def tabulate(n):
    size = 1 << n
    u = (1 << size)-1
    hull = hulls(n)
    parity = sum(1 << i for i in range(size) if i.bit_count() % 2)
    probes = [(i, 1 << i, parity if not i.bit_count() % 2 else u ^ parity)
              for i in range(size)]
    by_q = {}
    for q in range(2, size+1):
        by_q[q] = [(word(h, size), neighbourhood(h, hull, size), compose(h, u),
                    sum(v for v in h if v.bit_count() == 1)) for h in partitions(size, q)]
    for q in by_q:
        for r in range(q, size+1):
            hist = [0]*(size+1)
            own = odd = 0
            first = {}
            for ix, (na, sa, ca, pa) in enumerate(by_q[q]):
                for nb, sb, cb, pb in by_q[r][ix if q == r else 0:]:
                    found = 0
                    fail = False
                    for i, bit, wrong in probes:
                        l = sa[i] & ca[sb[i]]
                        h = sb[i] & cb[sa[i]]
                        if l == bit or h == bit:
                            found += 1
                        elif l & wrong and h & wrong:
                            fail = True
                    hist[found] += 1
                    own += pa | pb == u
                    odd += not fail
                    if found == size:
                        first.setdefault('universal', [na, nb])
                    elif (pa | pb) == u:
                        first.setdefault('private_fail', [na, nb])
                    if not fail and found < size:
                        first.setdefault('parity_fail', [na, nb])
            yield dict(n=n, q=q, r=r, pairs=sum(hist), identified=hist, private=own,
                       universal=hist[-1], parity=odd, first=first)


def tree(n):
    size = 1 << n
    u = (1 << size)-1
    cells = {}
    for k in range(1, n):
        half = 1 << (n-k-1)
        for i in range(1 << k):
            low = ((1 << half)-1) << (2*i*half)
            high = low << half
            cells[format(i, '0%db' % k)] = (u ^ (low | high), low, high)
    return cells


def spread(n, mode, removed=''):
    # One integer holds independent tests. A bit in live[p][k] means that
    # value k at prefix p is still possible for that test.
    size = 1 << n
    u = (1 << size)-1
    cells = tree(n)
    cells.pop(removed, None)
    live = {p: (u, u, u) for p in cells}
    ready = {}
    # First round from input columns only, via their fixed-coordinate masks.
    for p, blocks in cells.items():
        masks = []
        for block in blocks:
            cover = u
            for axis in range(n):
                side = sum(1 << i for i in range(size) if i >> axis & 1)
                if not (block & side):
                    cover &= ~side
                if not (block & ~side):
                    cover &= side
            masks.append(cover)
        ready[p] = tuple(masks)
    contacts = {}
    for p, bs in cells.items():
        contacts[p] = [(q, tuple(tuple(k for k, b in enumerate(cs) if a & b) for a in bs))
                       for q, cs in cells.items() if p != q and
                       (mode == 'all' or (mode == 'tree' and (p[:-1] == q or q[:-1] == p)))]
    rounds = 0
    while live != ready:
        rounds += 1
        live = ready
        ready = {}
        for p, active in live.items():
            update = list(active)
            for q, arcs in contacts[p]:
                for i, edge in enumerate(arcs):
                    accept = 0
                    for k in edge:
                        accept |= live[q][k]
                    update[i] &= accept
            ready[p] = tuple(update)
        if rounds >= 5_000_000:
            raise RuntimeError('unresolved')
    fixed = 0
    for p, active in live.items():
        for k, block in enumerate(cells[p]):
            if block.bit_count() == 1:
                fixed |= active[k] & ~(active[k-1] | active[k-2])
    return dict(n=n, mode=mode, removed=removed, slots=len(cells),
                identified=fixed.bit_count(), rounds=rounds)


def rows():
    for n in (2, 3):
        yield from tabulate(n)
    for n in range(2, 8):
        for mode in ['all', 'tree', 'none']:
            yield spread(n, mode)
        for prefix in tree(n):
            yield spread(n, 'all', prefix)


if __name__ == '__main__':
    for row in rows():
        print(json.dumps(row, separators=(',', ':')))
