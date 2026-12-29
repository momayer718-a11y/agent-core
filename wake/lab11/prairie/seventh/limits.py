"""Compare sign and inventory predictions against reachable sets, by length."""
from collections import Counter
from itertools import product, combinations_with_replacement
import sys
from first import bits, moves, winding, write
from contact import refine, contract, clash

usage = Counter()


def expanded(field, n):
    usage[field] += n
    if sum(usage.values()) > 30_000_000:
        raise RuntimeError(usage)


def prediction(t, k):
    n = len(t)
    d = sum(t[j - 1] == '+' and t[j] == '-' for j in range(n))
    spin = k == d and any(not any(t[j] == t[j-2] == s for j in range(n)) for s in '+-')
    off = (spin, 0, -1, -1)
    if t[1] != t[-1]:
        return off
    p = int(t[1] == '-')
    neg = [t[-i if p else i] != t[1] for i in range(n)]
    if neg[0] and not p:
        return off
    if any(neg[i] and neg[(i + 2) % n] and i != 0 for i in range(n)):
        return off
    alpha = int(not (neg[2] and not neg[3]))
    beta = int(not neg[0] and not (neg[-2] and not neg[-3]))
    return spin, 1 + int(neg[0]), d + alpha - k, n - d - beta - k


def pair_prediction(a, b):
    _, left, lo, hi = a
    _, right, low, high = b
    depth = max(lo, low) + 1
    weak = bool(left and right and depth <= min(hi, high))
    return weak, weak and left == right == 1, depth if weak else 0


def inputs(n):
    """Determine every frozen initial state directly from forbidden signs."""
    possible = []
    for x in range(0, 1 << n, 4):
        s = bits(n, x)
        if any(pattern in s+s[:3] for pattern in ('1100', '0011')):
            continue
        plus = minus = 0
        for j in range(n):
            if s[j] != s[(j+1) % n]:
                if s[j] == '0':
                    plus |= 1 << j
                else:
                    minus |= 1 << j
        possible.append((x, plus, minus))
    for t in range(1, (1 << n) - 1):
        yield t, [x for x, p, m in possible if t & p == p and t & m == 0]


def graph_for(n, t, frozen):
    graph, back = {}, {}
    queue = [x+1 for x in frozen]
    while queue:
        y = queue.pop()
        if y in graph:
            continue
        graph[y] = list(moves(n, t, y))
        for z, _, _ in graph[y]:
            back.setdefault(z, []).append(y)
            queue.append(z)
        if y & 3 in (0, 3):
            queue.append(y ^ 1)
    expanded('positions', len(graph))
    flags = {y: 0 for y in graph}
    for pair, marker in ((0, 1), (3, 2)):
        todo = [y for y in graph if y & 3 == pair]
        while todo:
            y = todo.pop()
            if flags[y] & marker:
                continue
            flags[y] |= marker
            todo.extend(back.get(y, ()))
    return graph, flags


def summarize(graph, flags, x, forecast):
    def closure(roots):
        todo = list(roots)
        seen = set(todo)
        while todo:
            for v, _, _ in graph[todo.pop()]:
                if v not in seen:
                    seen.add(v)
                    todo.append(v)
        return frozenset(seen)

    spin, kind, low, high = forecast
    k = x.bit_count()
    start = closure([x+1])
    observed = winding({v: graph[v] for v in start})
    if observed != spin:
        raise ValueError('spin', x, observed, forecast)
    states, ids, lines = [start], {start: 0}, []
    for group in states:
        opts = {flags[v] for v in group}
        if kind == 1:
            level = next(iter(group)).bit_count() - k
            expected = (level < high) + 2 * (level > low)
            if opts != {expected}:
                raise ValueError('options', x, forecast, level, opts, expected)
        record = [sum(1 << q for q in opts)]
        for pair in (0, 3):
            after = closure(v ^ 1 for v in group if v & 3 == pair)
            if not after:
                record.append(-1)
                continue
            if after not in ids:
                ids[after] = len(ids)
                states.append(after)
            record.append(ids[after])
        lines.append(tuple(record))
    expanded('subsets', len(states))
    return contract(lines, refine(lines, True)), len(states), len(start)


def real_pair(a, b):
    graph = {}
    good = True
    queue = [(0, 0)]
    while queue:
        u = queue.pop()
        if u in graph:
            continue
        i, j = u
        good = good and not clash(a[i][0], b[j][0])
        graph[u] = [v if min(v) >= 0 else None for v in zip(a[i][1:], b[j][1:])]
        queue.extend(v for v in graph[u] if v is not None)
    expanded('products', len(graph))
    stack, done = set(), set()

    def cycle(u):
        if u is None or u in done:
            return False
        if u in stack:
            return True
        stack.add(u)
        if any(cycle(v) for v in graph[u]):
            return True
        stack.remove(u)
        done.add(u)
        return False

    recurring = cycle((0, 0))
    depth, u = 0, (0, 0)
    while recurring and u is not None:
        depth += 1
        v, seen = u, set()
        while v is not None and v not in seen:
            seen.add(v)
            v = graph[v][1]
            if v is not None:
                v = graph[v][0]
        if v is not None:
            return recurring, good, depth
        u = graph[u][0]
    return recurring, good, 0


def expected_count(n):
    f = [0, 1]
    for _ in range(n):
        f.append(f[-2] + f[-1])
    return 2 * (f[(n-2)//2+2] * f[(n-3)//2+2] - 1)


def run():
    sys.setrecursionlimit(20000)
    graphs, classes = {}, {}
    checked = {}
    source = {}
    with open('checked.txt', 'x') as evidence, open('orders.txt', 'x') as orders:
        write(evidence, 'n signs initial spin kind L U type subsets isolated')
        write(orders, 'n m frozen spin weak strong spinWeak spinStrong firstTail')
        for n in range(4, 13):
            group = Counter()
            for t, frozen in inputs(n):
                graph, flags = graph_for(n, t, frozen)
                signs = bits(n, t, '-+')
                for x in frozen:
                    predicted = prediction(signs, x.bit_count())
                    try:
                        machine, count, initial = summarize(graph, flags, x, predicted)
                    except ValueError:
                        print('disagreement', signs, bits(n, x))
                        raise
                    h = graphs.setdefault(machine, len(graphs)+1)
                    group[h, predicted] += 1
                    source.setdefault((h, predicted), (signs, bits(n, x)))
                    write(evidence, n, signs, bits(n, x), *predicted, h, count, initial)
            classes[n] = group
            suitable = sum(v for (_, (spin, kind, _, _)), v in group.items()
                           if spin and kind == 1)
            assert suitable == expected_count(n)
            machines = {h: g for g, h in graphs.items()}
            for i, j in combinations_with_replacement(machines, 2):
                if (i, j) not in checked:
                    checked[i, j] = checked[j, i] = real_pair(machines[i], machines[j])
            for m in classes:
                total = [0] * 7
                for (i, a), (j, b) in product(group, classes[m]):
                    actual = checked[i, j]
                    guess = pair_prediction(a, b)
                    if actual != guess:
                        raise ValueError('pair', source[i, a], source[j, b], actual, guess)
                    spin = a[0] and b[0]
                    weak, strong, depth = actual
                    assert (spin and weak) == bool(a[0] and b[0] and a[1] == b[1] == 1)
                    w = group[i, a] * classes[m][j, b]
                    for u, result in enumerate((1, spin, weak, strong, spin and weak,
                                                spin and strong, depth == 1)):
                        total[u] += result * w
                write(orders, n, m, *total)
            print(n, sum(group.values()), 'suitable', suitable, 'tables', len(graphs),
                  'cumulative', usage, sum(usage.values()), flush=True)
    with open('alltypes.txt', 'x') as out:
        write(out, 'type options,plus,minus')
        for machine, h in graphs.items():
            write(out, h, *(','.join(map(str, r)) for r in machine))


if __name__ == '__main__':
    run()
