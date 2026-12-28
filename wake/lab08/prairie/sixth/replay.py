"""Independent checks. No imports from the simulator or its controller."""
from random import Random


def new_fixture(n, seed):
    r = Random(seed)
    nodes = list(range(n))
    ring = nodes.copy()
    r.shuffle(ring)
    left, right = r.sample(range(n), 2)
    arcs = {}
    for v in nodes:
        u = ring[(ring.index(v)+1) % n]
        w = -1 if v == left else -2 if v == right else r.choice(sorted(set(nodes)-{u, v}))
        arcs[v] = u, w
    initial = bytes(r.randrange(2) for _ in nodes)
    pair = r.sample(range(n), 2)
    r.shuffle(nodes)
    return arcs, initial, pair, nodes


def route(arcs, state, v):
    while v >= 0:
        edge = state[v]
        state[v] = 1 - edge
        v = arcs[v][edge]
    return -1-v


def last_item(row):
    # Route the common prefix once. Put the exceptional item last every time.
    n = row['n']
    g, initial, (a, b), word = new_fixture(n, row['seed'])
    assert (a, b) == (row['a'], row['b'])
    state = bytearray(initial)

    def counterfactual():
        left = route(g, state.copy(), a)
        right = route(g, state.copy(), b)
        return left, right

    l, r = counterfactual()
    assert row['zero'] == 'LR'[l]+'LR'[r]
    delta = r-l
    peak, first, hits, t = abs(delta), 0, 0, 0
    at_start = (delta, hits) if row['start'] == 0 else None
    for rnd in range(1, row['rounds']+1):
        for v in word:
            route(g, state, v)
            l, r = counterfactual()
            t += 1
            if r-l != delta:
                assert abs(r-l-delta) == 1
                first = first or t
                hits += 1
                delta = r-l
                peak = 1
        if rnd == row['start']:
            at_start = delta, hits
    assert (peak, first, hits) == (row['peak'], row['first'], row['hits'])
    assert at_start == (delta-row['drift'], hits-row['per_hits'])
    return 2+3*t


def piles(g, initial, mask):
    # Split all waiting items at one node in a batch, including full pairs.
    n = len(g)
    state = list(initial)
    count = [(mask >> j) & 1 for j in range(n)] + [0, 0]
    todo = [v for v in range(n) if count[v]]
    while todo:
        v = todo.pop()
        amount, count[v] = count[v], 0
        a, b = g[v]
        for u, number in ((a, (amount+1-state[v])//2), (b, (amount+state[v])//2)):
            if u >= 0 and number and not count[u]:
                todo.append(u)
            count[u] += number
        state[v] ^= amount & 1
    assert count[-1] + count[-2] == mask.bit_count()
    return count[-2]


def subsets(row):
    if 'seed' in row:
        g, state, (a, b), _ = new_fixture(row['n'], row['seed'])
    else:
        k = 3*row['d']-1
        g = {i: (i+1, k + int(i == k-1)) for i in range(k)}
        g[k], g[k+1] = (k+1, -1), (0, -2)
        state = [int(x) for x in reversed(format(row['z']-1, '0%db' % k))]
        state = bytes([1-x for x in state] + [1, 1])
        a, b = 0, 1
    x, y = bytearray(state), bytearray(state)
    assert route(g, x, a) == route(g, y, b)
    total = 1 << len(g)
    found = [(m.bit_count(), m) for m in range(total) if piles(g, x, m) != piles(g, y, m)]
    assert (total, len(found)) == (row['tested'], row['separated'])
    assert min(found, default=(0, 0)) == (row['shortest'], row['mask'])
    return 2 + len(g)*total


def gate(x, h, v, k):
    # Integers for the digits. Write out both gate visits, including the return.
    def digits(z, w):
        return (z+w) % (2*h), 'B' if z < h <= z+w else 'A'

    a = b = 0
    if v == k:
        at = 'A'
    else:
        x, at = digits(x, 1 << v)
    returned = 0
    while True:
        if at == 'A':
            a = 1-a
            if a == 0:
                answer = 0
                break
            at = 'B'
        else:
            b = 1-b
            if b == 0:
                answer = 1
                break
            returned += 1
            x, at = digits(x, 1)
    assert returned == 1 and (a, b) == (answer, 1-answer)
    # The gate chosen for the second item is ready to exit directly.
    return x, answer


def controlled(row):
    d, z = row['d'], row['z']
    k = 3*d-1
    h = 2 ** (k-1)
    # First B exits R for both. Track the two actual values and candidate interval.
    x, y, t = z, z+1, 1
    low, high = 1, h-1
    checks = exceptions = comparisons = 0
    steps = [(2**i+1, i) for i in range(k-1, -1, -1)] + [(1, k)]
    while low < high:
        pivot = low + (high-low+1)//2
        distance = (h-(x + pivot-z)) % (2*h)
        plan = []
        for amount, i in steps:
            copies, distance = divmod(distance, amount)
            plan.extend([(amount, i)] * copies)
        assert not distance and len(plan) <= k
        plan.append((h+1, k-1))
        for index, (amount, v) in enumerate(plan):
            reading = index == len(plan)-1
            t += 1
            p, l = gate(x, h, v, k)
            q, r = gate(y, h, v, k)
            assert p == (x+amount) % (2*h) and q == (y+amount) % (2*h)
            if v == k-1:
                checks += 1
                assert (l, r) == (x < h or x == 2*h-1, y < h or y == 2*h-1)
                if 2*h-1 in (x, y):
                    assert not reading
                    exceptions += 1
            if reading:
                comparisons += 1
                assert (x, y) == (h+z-pivot, h+z+1-pivot)
                assert (l, r) == (z < pivot, z+1 < pivot)
            if l != r:
                assert (t, exceptions) == (row['feedback'], row['errors'])
                assert t <= 1+2*(k-1)*(k+1)
                return t, checks, exceptions, comparisons
            x, y = p, q
            t += 1
        if l:
            high = pivot-1
        else:
            low = pivot
        assert low <= z < z+1 <= high
    raise AssertionError('missed adjacent pair')


def outputs(h, z, a, b, digits, weight):
    # Settle feedback in waves. Counts do not depend on item order.
    p = 0
    while True:
        cross = (z+weight+p+h)//(2*h)
        to_a = a+digits+p-cross
        to_b = b+cross+(to_a+1)//2
        if to_b//2 == p:
            return to_b-p
        assert to_b//2 > p
        p = to_b//2


def fixed(d, data):
    k, n = 3*d-1, 3*d+1
    h = 2**(k-1)
    assert [r['z'] for r in data] == list(range(1, h-1))
    for label in ('original', 'reverse', 'shuffle'):
        rng = Random(71000+d)
        word = []
        while len(word) < 128:
            order = list(range(n))
            if label == 'original':
                order.reverse()
            if label == 'shuffle':
                rng.shuffle(order)
            word += order
        a = b = digits = weight = 0
        first = {}
        for t, v in enumerate(word[:128], 1):
            if v == k:
                a += 1
            elif v == k+1:
                b += 1
            else:
                digits += 1
                weight += 2**v
            low, high = 1, h-1
            left = outputs(h, low, a, b, digits, weight)
            right = outputs(h, high, a, b, digits, weight)
            if left == right:
                continue
            assert right == left+1
            while high-low > 1:
                mid = (low+high)//2
                if outputs(h, mid, a, b, digits, weight) == left:
                    low = mid
                else:
                    high = mid
            first.setdefault(low, t)
        assert all(r[label] == first.get(r['z'], 0) for r in data)


def review(detail):
    results = []
    for d in range(2, 6):
        data = [r for r in detail if r['d'] == d]
        fixed(d, data)
        rows = [controlled(r) for r in data]
        steps, checks, exceptions, comparisons = zip(*rows)
        results.append(dict(d=d, pairs=len(rows), first_min=min(steps), first_max=max(steps),
                            total=sum(steps), probes=sum(checks), midpoints=sum(comparisons),
                            shift_exceptions=sum(exceptions), midpoint_exceptions=0))
    return results
