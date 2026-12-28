"""Positive angular advances, arbitrary phase, no start signal."""
from collections import deque
from itertools import combinations
from math import gcd
from wheel import write, bit


def shapes():
    for m in range(3, 10):
        for mask in range(1, (1 << m)-1):
            if min(((mask | mask << m) >> i) % (1 << m) for i in range(m)) == mask:
                for a, b in combinations(range(1, m), 2):
                    yield m, a, b, mask


def advances(m, a, b, mask, table, blind):
    # A state on a still correct trajectory is (residue k, shaft s).
    # In blind trials the shaft includes the bit d.
    result = []
    for s in range(m*(1+blind)):
        d, r = divmod(s, m)
        f = bit(mask, r)
        def step(i):
            if blind:
                j = 2*d + (i & 1)
                return m*bit(table, j) + (r+(a if bit(table, 4+j) else b)) % m
            return (r+(a if bit(table, 2*i+f) else b)) % m
        result.append((f, step(0), step(1), step(2), step(3)))
    return result


def settle(m, moves):
    # Powers of the empty-input image of the full start set eventually cycle.
    # Cache all states proven safe. All seeds must reach safety.
    safe, unsafe = set(), set()

    def ok(initial):
        stack = [(initial, 0)]
        seen = set()
        while stack:
            p = stack.pop()
            if p in safe or p in seen:
                continue
            s, k = p
            f, z, o, Z, O = moves[s]
            if p in unsafe or (k and f != (k == 3)):
                unsafe.add((initial, 0))
                return False
            seen.add(p)
            stack.append((z if k else Z, k))
            stack.append((o if k else O, (k+1) % 4))
        safe.update(seen)
        return True

    waits = []
    for s in range(m):
        visited = set()
        while not ok(s):
            if s in visited:
                return None
            visited.add(s)
            s = moves[s][3]
        waits.append(len(visited))
    return max(waits)


def witness(m, moves, wait):
    """A normal episode after the minimum warmup. Flip just the contact."""
    paths = {}
    for start in range(m):
        r = start
        for _ in range(wait):
            r = moves[r][3]
        paths.setdefault((r, 0), (start, ''))
    todo = deque(paths)
    while todo:
        r, k = todo.popleft()
        origin, w = paths[r, k]
        for x in (0, 1):
            p = moves[r][1+2*(k == 0)+x], (k+x) % 4
            if p not in paths:
                paths[p] = origin, w+str(x)
                todo.append(p)
    return paths


def causal(m, a, b, moves, wait):
    paths = witness(m, moves, wait)
    for (r, k), (origin, w) in paths.items():
        for x in (0, 1):
            j = 1+2*(k == 0)+x
            step = (moves[r][j]-r) % m
            other = next(((u, c) for u, c in paths if bool(c) == bool(k)
                          and moves[u][0] != moves[r][0]
                          and (moves[u][j]-u) % m != step), None)
            if other is None:
                continue
            alt = (r+a+b-step) % m
            # q stays correct until the first discrepancy.
            queue = deque([(alt, (k+x) % 4, '')])
            seen = set()
            while queue:
                s, h, suffix = queue.popleft()
                if (s, h) in seen:
                    continue
                seen.add((s, h))
                if h and moves[s][0] != (h == 3):
                    return (origin, w, x, step, *paths[other], suffix+'1')
                for y in (0, 1):
                    queue.append((moves[s][1+2*(h == 0)+y], (h+y) % 4, suffix+str(y)))
    return ('-',)*7


def predicted(m, a, b, mask):
    return (m % 3 == 0 and (a % 3 == 0) != (b % 3 == 0)
            and all(bit(mask, r) == bit(mask, r % 3) for r in range(m)))


def survey():
    summary = [('m','a','b','mask','gcd','pred','live','blind','live_fail','blind_fail')]
    hits = [('m','a','b','mask','mode','table','W','origin','prefix','x',
             'step','other_origin','other_prefix','suffix')]
    for shape in shapes():
        m, a, b, mask = shape
        counts = []
        for blind in (False, True):
            count = 0
            for table in range(256):
                moves = advances(*shape, table, blind)
                wait = settle(m, moves)
                if wait is not None:
                    count += 1
                    proof = ('-',)*7 if blind else causal(m, a, b, moves, wait)
                    hits.append((*shape, 'blind' if blind else 'live',
                                 f'{table:02x}', wait, *proof))
            counts.append(count)
        summary.append((*shape, gcd(m, a, b), int(predicted(*shape)), *counts,
                        *(256-c for c in counts)))
    return {'shapes.csv': summary, 'hits.csv': hits}


if __name__ == '__main__':
    write(survey())
