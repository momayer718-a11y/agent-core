"""One omitted opportunity. Both copies share every subsequent clock decision."""
from collections import Counter, deque
from itertools import product
from clocks import assignments, Schedule, partition
from contact import parse
from first import write

usage = Counter()
cap = {'shared': 18_000_000, 'rates': 12_000_000, 'periodic': 6_000_000}


def add(field, n):
    usage[field] += n
    if usage[field] > cap[field]:
        raise RuntimeError(usage)


def primary():
    rows = parse()
    cases = [(i, j) for group, i, j in assignments() if group == 'M']
    for i, j in sorted(cases, key=lambda z: (sum(rows[u-1][0] for u in z), *z)):
        yield i, j, Schedule(rows[i-1], rows[j-1])


def pair_graph(rule):
    n, x = rule.N, rule.initial
    y = rule.b(x, n)
    assert x != y
    states, ids, roots = [], {}, []

    def number(state):
        if state not in ids:
            ids[state] = len(states)
            states.append(state)
        return ids[state]

    # The first n rounds fail in both copies in either order.
    for p in range(n):
        for order in (0, 1):
            lit = y if not order else rule.a(y, p)
            roots.append(number((lit, x, (p+1) % n, 0)))

    edges = []
    for u, v, i, j in states:
        a, b = rule.a(u, i), rule.b(u, j)
        c, d = rule.a(v, i), rule.b(v, j)
        f, g = rule.b(a, j), rule.b(c, j)
        k, h = (i+1) % n, (j+1) % (n+1)
        ab = number((f, g, k, h))
        ba = number((rule.a(b, i), rule.a(d, i), k, h))
        first = int(f != a) + 2 * (u != b) if j == n else 0
        second = int(g != c) + 2 * (v != d) if j == n else 0
        edges.append((ab, ba, first, second))
    add('shared', len(edges))
    return roots, edges


def split(edges, roots, winner, fixed=False):
    """Prefix unrestricted. In the recurrent part forbid the other copy's hits."""
    bad = 3 - winner
    reduced = [(e[0], e[1], e[bad] | (2 if fixed else 0)) for e in edges]
    part, _ = partition(reduced, True)
    reverse = [[] for _ in edges]
    reason = {}
    for u, e in enumerate(edges):
        for i in (0, 1):
            v = e[i]
            reverse[v].append((u, i))
            if (e[winner+2] & (1 << i) and not reduced[u][2] & (1 << i)
                    and part[u] == part[v]):
                reason.setdefault(u, (i, True))
    todo = deque(reason)
    while todo:
        for v, i in reverse[todo.popleft()]:
            if v not in reason:
                reason[v] = (i, False)
                todo.append(v)
    matches = [i for i, u in enumerate(roots) if u in reason]
    if not matches:
        return matches, None
    which = matches[0]
    u, path = roots[which], ''
    while not reason[u][1]:
        t = reason[u][0]
        u, path = edges[u][t], path + str(t)
    t = reason[u][0]
    begin = edges[u][t]
    prev = {begin: None}
    todo = deque([begin])
    while u not in prev:
        v = todo.popleft()
        for i in (0, 1):
            w = reduced[v][i]
            if not reduced[v][2] & (1 << i) and part[v] == part[w] and w not in prev:
                todo.append(w)
                prev[w] = v, i
    loop = ''
    while u != begin:
        u, i = prev[u]
        loop = str(i) + loop
    return matches, (which//2, which % 2, path, str(t) + loop)


def flags(n, outcomes):
    return ''.join(str(int(i in outcomes[0]) + 2 * (i in outcomes[1])) for i in range(n))


def shared():
    selected, saved = None, {}
    with open('shared.txt', 'x') as out, open('loops.txt', 'x') as loops:
        write(out, 'i j N size either eventualAB')
        write(loops, 'i j p winner fixed prefix cycle')
        for q, (i, j, rule) in enumerate(primary(), 1):
            roots, edges = pair_graph(rule)
            answers = []
            for fixed in (False, True):
                both = []
                for winner in (0, 1):
                    starts, walk = split(edges, roots, winner, fixed)
                    both.append(set(starts))
                    if starts:
                        if selected is None:
                            selected = i, j, rule, roots, edges
                        if (fixed, winner) not in saved:
                            p, first, path, cycle = walk
                            prefix = '0'*rule.N + str(first) + path
                            write(loops, i, j, p, winner, fixed, prefix, cycle)
                            saved[fixed, winner] = i, j, p, len(prefix), len(cycle)
                answers.append(flags(len(roots), both))
            write(out, i, j, rule.N, len(edges), *answers)
            if q % 50 == 0 or q == 324:
                print(q, usage, saved, flush=True)
    return selected


def eventually(start, transition, known, field):
    path, order, hits = {}, [], []
    v = start
    while v not in known and v not in path:
        path[v] = len(order)
        order.append(v)
        v, event = transition(v)
        hits.append(event)
    add(field, len(order))
    if v in known:
        status = known[v]
    else:
        status = 0
        for hit in hits[path[v]:]:
            status |= hit
    known.update(dict.fromkeys(order, status))
    return status


def speed(rule, fast, r):
    N = rule.N
    x, y = rule.initial, rule.b(rule.initial, N)
    known = {}

    def transition(v):
        z, i, j = v
        success = 0
        if fast == 'A':
            for _ in range(r):
                z = rule.a(z, i)
                i = (i+1) % N
            w = rule.b(z, j)
            return (w, i, (j+1) % (N+1)), int(j == N and w != z)
        for _ in range(r):
            w = rule.b(z, j)
            success |= j == N and w != z
            z, j = w, (j+1) % (N+1)
        return (rule.a(z, i), (i+1) % N, j), success

    def state(z, i, remaining):
        if fast == 'A':
            return z, i, 0
        for j in range(remaining):
            z = rule.b(z, j)
        return rule.a(z, i), (i+1) % N, remaining

    result = []
    for p in range(N):
        for rem in range(1 if fast == 'A' else r):
            hot, cold = [eventually(state(z, p, rem), transition, known, 'rates')
                         for z in (y, x)]
            result.append(str(hot + 2*cold))
    return ''.join(result)


def rates():
    stats = Counter()
    with open('rates.txt', 'x') as out:
        write(out, 'i j fast ratio states')
        for q, (i, j, rule) in enumerate(primary(), 1):
            for fast, limits in (('A', range(1, 7)), ('B', range(2, 7))):
                for r in limits:
                    result = speed(rule, fast, r)
                    write(out, i, j, fast, r, result)
                    stats.update(result)
            if q % 50 == 0 or q == 324:
                print(q, usage, stats, flush=True)


def short(case):
    with open('short.txt', 'x') as out:
        write(out, 'i j word states')
        if case is None:
            return
        i, j, rule, roots, edges = case
        for period in range(1, 9):
            data = Counter()
            for word in product((0, 1), repeat=period):
                def next_pair(v):
                    u, pos = v
                    e, choice = edges[u], word[pos]
                    result = ((e[2] >> choice) & 1) + 2*((e[3] >> choice) & 1)
                    return (e[choice], (pos+1) % period), result

                known, result = {}, []
                for p in range(rule.N):
                    root = roots[2*p+word[rule.N % period]]
                    status = eventually((root, (rule.N+1) % period),
                                        next_pair, known, 'periodic')
                    result.append(str(status))
                data.update(result)
                write(out, i, j, ''.join(map(str, word)), ''.join(result))
            print('period', period, usage, data, flush=True)


if __name__ == '__main__':
    case = shared()
    rates()
    short(case)
