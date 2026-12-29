"""Eventual fates by SCCs of the forward modular edge graph."""
from array import array
from functools import lru_cache
from itertools import product


def graph(m, n):
    size = m ** (n - 1)
    # State number is the first n-1 clockwise differences in base m.
    # Last difference follows from closure. A successful tick has at most
    # one inverse for a given site, so both graphs fit in rectangular arrays.
    forward = array('i', [-1]) * (size * n)
    reverse = array('i', [-1]) * (size * n)
    far, value, degree = bytearray(size), bytearray(size), bytearray(size)
    place = [m ** i for i in reversed(range(n - 1))] + [0]
    for k, prefix in enumerate(product(range(m), repeat=n - 1)):
        d = prefix + ((-sum(prefix)) % m,)
        value[k] = n + sum(d) // m - d.count(m - 1)
        for i, a in enumerate(d):
            if 2 <= a <= m - 2:
                far[k] |= 1 << i
            b = d[i - 1]
            if a == m - 1 or b == 1:
                continue
            h = (k + place[i] * (m - 1 if a == 0 else -1)
                 + place[i - 1] * (1 - m if b == m - 1 else 1))
            forward[k * n + i] = h
            assert reverse[h * n + i] == -1
            reverse[h * n + i] = k
            degree[k] += 1
    return forward, reverse, far, value, degree


def postorder(edges, n):
    size = len(edges) // n
    seen = bytearray(size)
    order = array('i')
    path = []
    for k in range(size):
        if seen[k]:
            continue
        path.append(k * n)
        seen[k] = 1
        while path:
            offset = path.pop()
            u = offset // n
            for j in range(offset, u * n + n):
                v = edges[j]
                if v >= 0 and not seen[v]:
                    if j + 1 < u * n + n:
                        path.append(j + 1)
                    else:
                        # Last child: use a negative marker for the return.
                        path.append(~u)
                    seen[v] = 1
                    path.append(v * n)
                    break
            else:
                order.append(u)
                while path and path[-1] < 0:
                    order.append(~path.pop())
    assert len(order) == size
    return order


def prediction(m, n, mask, a):
    result = set()
    keep = mask
    while True:
        s = keep.bit_count()
        for w in range(a - (mask ^ keep).bit_count(), a + 1):
            if not s and abs(m * w) <= n:
                result.add((0, w, abs(m * w) == n))
            if s and m >= 5 and 3 * s - n < m * w < n + (m - 3) * s:
                result.add((keep, w, False))
        if not keep:
            return result
        keep = (keep - 1) & mask


def phases(k, m, n):
    p = [0] * n
    for i in range(n - 1, 0, -1):
        k, p[i] = divmod(k, m)
    for i in range(1, n):
        p[i] = (p[i - 1] + p[i]) % m
    return ''.join(map(str, p))


def census(m, n):
    forward, reverse, far, value, degree = graph(m, n)
    order = postorder(reverse, n)
    del reverse
    assigned = array('i', [-1]) * len(order)
    endings = []
    rows = [[0] * 8 for _ in range(n + 1)]
    cyclic = sinks = closed_far = retain = keep_all = triple = errors = pairs = 0
    first = None
    expected = lru_cache(maxsize=None)(lambda mask, a: prediction(m, n, mask, a))
    while order:
        k = order.pop()
        if assigned[k] != -1:
            continue
        number = len(endings)
        stack = [k]
        assigned[k] = number
        mask, a = far[k], value[k] - n
        count = steps = actions = 0
        child = set()
        forecast = expected(mask, a)
        while stack:
            u = stack.pop()
            assert far[u] == mask and value[u] - n == a
            count += 1
            steps += degree[u]
            for i in range(n):
                v = forward[u * n + i]
                if v < 0:
                    continue
                if assigned[v] < 0:
                    stack.append(v)
                    assigned[v] = number
                if assigned[v] == number:
                    actions |= 1 << i
                else:
                    child.add(assigned[v])
        targets = set()
        for j in child:
            targets.update(endings[j])
        if not child:
            sinks += 1
            closed_far += bool(mask)
        if actions:
            assert actions == (1 << n) - 1
            cyclic += 1
            targets.add((mask, a, False))
        elif not steps:
            targets.add((mask, a, True))
        endings.append(targets)
        if targets != forecast:
            errors += count
            if first is None:
                first = (phases(k, m, n), sorted(targets - forecast), sorted(forecast - targets))
        ws = {w for j, w, _ in targets if j == 0}
        stop = any(dead for _, _, dead in targets)
        live = any(not j and not dead for j, _, dead in targets)
        persistent = any(j for j, _, _ in targets)
        retain += count * persistent
        keep_all += count * bool(mask and any(j == mask for j, _, _ in targets))
        triple += count * (persistent and stop and live)
        pairs += count * len(targets)
        r = mask.bit_count()
        row = rows[r]
        predicted = {w for w in range(a - r, a + 1) if abs(w * m) <= n}
        for i, flag in enumerate((True, bool(ws), len(ws) > 1, stop,
                                  stop and live, not ws, predicted != ws)):
            row[i] += count * flag
        row[-1] += steps
    print(m, n, len(assigned), len(endings), cyclic, sinks, closed_far,
          retain, keep_all, triple, pairs, errors, flush=True)
    if first:
        print('#', m, n, *first)
    for r, row in enumerate(rows):
        print('R', m, n, r, *row, flush=True)


def main():
    print('m n starts components moving closed closed_far can_retain '
          'retain_every_initial_far_nonempty triple start_fate_pairs errors')
    for m in range(4, 8):
        for n in range(3, 9):
            census(m, n)


if __name__ == '__main__':
    main()
