"""Independent checks for the moving boundary. Ranks and sites start at 1."""
from itertools import permutations
from collections import Counter
from audit import (check, records, compare, graph, grouped, observed_joins,
                   forward, positions, signals, contributions)


def static(p, c, j, b):
    # Work directly with sets. To try a forbidden move of x, clear only the
    # items on the way, pairing each with the most favourable opposite item.
    h = j - (c[p[j-1]-1] == b)
    t = j - (c[j-1] == b)
    a, z = p[:h], p[h:]
    send = {x for x in a if x > t}
    receive = {x for x in z if x <= t}
    d = len(send)+len(receive)
    if any(c[x-1] != b for x in send) or any(c[x-1] == b for x in receive):
        return 2, d
    for i, x in enumerate(a):
        if x <= t and c[x-1] == b:
            blockers = {w for w in a[i+1:] if w > x}
            if blockers <= send:
                choices = sorted(receive)
                need = len(blockers) + (h < j)
                if not need or (need <= len(choices) and choices[need-1] < x):
                    return 1, d
    for i, x in enumerate(z):
        if x > t and c[x-1] != b:
            blockers = {w for w in z[:i] if w < x}
            if blockers <= receive:
                choices = sorted(send, reverse=True)
                need = len(blockers) + (h == j)
                if not need or (need <= len(choices) and choices[need-1] > x):
                    return 1, d
    return 0, d


def delay(p, c, j, s, b):
    e = c[p[s-1]-1]
    for _ in range(3):
        h = j - (e == b)
        p = sorted(p[:h]) + sorted(p[h:])
        if c[p[s-1]-1] == e:
            return True
        e = 1-e
    return False


def full(p):
    return all(set(p[:i]) != set(range(1, i+1)) for i in range(1, len(p)))


def audit_centres(source):
    totals = Counter()
    for n in range(3, 8):
        ps = list(permutations(range(1, n+1)))
        adj = graph(ps)
        offset = 0
        for number in range(1, 2**(n-1)):
            colour = format(number, '0%db' % n)
            c = tuple(map(int, colour))
            links = observed_joins(ps, adj, colour)
            guarantees = [grouped(p, c, link) for p, link in zip(ps, links)]
            states = [positions(p, colour, n) for p in ps]
            for j in range(2, n):
                plain = signals(states, 1 << (n-j), adj)
                read = [c[p[j-1]-1] for p in ps]
                for b in range(2):
                    done, jam = forward(adj, read, j, b)
                    union = 0
                    for starts in done.values():
                        check(not (union & starts), (n, c, j, b, 'multiple doses'))
                        union |= starts
                    row = dict(n=n, colour=colour, j=j, b=b, total=len(ps),
                               possible=union.bit_count(), universal=len(ps)-jam.bit_count(),
                               verdict_errors=0, dose_errors=0, B=0, C=0,
                               max_B=0, max_C=0, bound_errors=0, first=None)
                    for i, p in enumerate(ps):
                        kind, d = static(p, c, j, b)
                        check((union >> i & 1) == (kind != 2) and
                              (jam >> i & 1) == (kind != 0), (p, c, j, b, kind))
                        if kind < 2:
                            check(done.get(d, 0) >> i & 1, (p, c, j, b, d))
                        if not kind and d >= 2 and plain[i] != {d}:
                            check(d in plain[i] and d <= n-3, (p, c, j, b, d))
                            row['B'] += 1
                            row['max_B'] = max(d, row['max_B'])
                            if d not in guarantees[i]:
                                row['C'] += 1
                                row['max_C'] = max(d, row['max_C'])
                    compare(source, row)
                    totals.update({k: row[k] for k in ['total', 'possible', 'universal', 'B', 'C']})
                    if n <= 6:
                        for s in range(1, n+1):
                            if j != s:
                                check(all(delay(p, c, j, s, b) for p in ps), (n, c, j, s, b))
                                offset += len(ps)
        if n <= 6:
            compare(source, dict(n=n, offset=offset, without_short_run=0, first=None))
            totals['offset'] += offset
    print('centred and offset', dict(totals))


def trace(p, c, j):
    # Forward run for one start, independent of any dynamic program over permutations.
    seen = set()
    work = [(p, 1, 0)]
    terminal = set()
    while work:
        q, e, d = work.pop()
        if (q, e, d) in seen:
            continue
        seen.add((q, e, d))
        check(len(seen) < 2_000_000, 'unresolved trace')
        active = False
        if c[q[j-1]-1] != e:
            work.append((q, 1-e, d+1))
            active = True
        for i in range(1, len(q)):
            if i != j-e and q[i-1] > q[i]:
                work.append((q[:i-1]+(q[i], q[i-1])+q[i+1:], e, d))
                active = True
        if not active:
            terminal.add((q, d))
    return terminal


def audit_family(source):
    check(not extension((6, 7, 3, 5, 4, 1, 2), (3, 1, 2, 7, 6, 5, 4)),
          'counterexample to using just the first high rank')
    total = 0
    for d in range(2, 66):
        n, j = d+3, 1+d//2
        x = n-j-1
        # x is the first stationary high rank.
        c = tuple(int(i >= x and i != x+2) for i in range(1, n+1))
        high = tuple(range(x+3, n+1))
        low = tuple(range(1, x))
        def orders(side):
            return permutations(side) if d <= 5 else (side, tuple(reversed(side)))
        count = 0
        for u in orders(high):
            for v in orders(low):
                p = u+(x, x+2, x+1)+v
                count += 1
                check(static(p, c, j, 1) == (0, d) and full(p), p)
                if d <= 5:
                    check(trace(p, c, j) == {(tuple(sorted(p)), d)}, p)
                # Rotate which high item is used. The first one alone
                # need not reach every start if another larger item follows.
                for cut in range(1, n-2):
                    r = min(len(u)-1, cut-1)
                    h = cut-1-r
                    z = (x,) + u[:r] + v[:h] + (u[r], x+2, x+1) + u[r+1:] + v[h:]
                    check(extension(p, z), (p, z))
                weights = contributions(p, c, set(range(1, n-2)))
                check(weights[0] == 1 and weights[1] > d, (p, weights))
        compare(source, dict(d=d, method='all' if d <= 5 else 'static',
                             total=count, errors=0, first=None))
        total += count
    check(next(source, None) is None, 'extra wall records')
    print('minimal family', total)


def extension(p, z):
    # All increasing pairs of p must stay in that order.
    rank = {x: i for i, x in enumerate(z)}
    return all(rank[x] < rank[y] for i, y in enumerate(p) for x in p[:i] if x < y)


def audit_wall():
    source = records('wall')
    audit_centres(source)
    audit_family(source)


if __name__ == '__main__':
    audit_wall()
