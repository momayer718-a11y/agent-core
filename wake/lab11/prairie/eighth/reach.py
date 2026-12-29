"""Backward search in clock coordinates. No appeal to a winding formula."""
from collections import deque
from itertools import product


def decode(k, m, n):
    p = [0] * n
    for i in range(n - 1, 0, -1):
        k, p[i] = divmod(k, m)
    return p


def base_shift(p, m, t):
    # A step at zero moves the frame. The other digits move oppositely.
    k = 0
    for v in p[1:]:
        k = m * k + (v - t) % m
    return k


def search(m, n, undo_zero=-1):
    size = m ** (n - 1)
    places = [m ** i for i in reversed(range(n))]
    r = bytearray(size)
    s = bytearray(size)
    seeds = {}
    out = [0] * (n + 1)
    for k, tail in enumerate(product(range(m), repeat=n - 1)):
        p = (0,) + tail
        total = far = moves = 0
        for i, a in enumerate(p):
            b = p[(i + 1) % n]
            d = (b - a) % m
            total += -1 if d == m - 1 else d
            far += 2 <= d <= m - 2
            moves += (a - b) % m != 1 and (a - p[i - 1]) % m != 1
        assert total % m == 0
        r[k], s[k] = far, total // m + n
        out[far] += moves
        if not far or not moves:
            # (w, stopped), w=None would denote a non-near deadlock.
            key = (None if far else total // m, not moves)
            seeds.setdefault(key, []).append(k)
    assert sum(out) == n * (m - 1) ** 2 * m ** (n - 3)
    labels = list(seeds)
    seen = [0] * size
    incoming = 0
    for j, key in enumerate(labels):
        bit = 1 << j
        todo = deque(seeds[key])
        for k in todo:
            seen[k] |= bit
        while todo:
            k = todo.popleft()
            p = decode(k, m, n)
            first = (seen[k] & (bit - 1)) == 0
            for i, a in enumerate(p):
                # Undo one tick. A refused tick would have been one ahead.
                if (a - p[i - 1]) % m == 2 or (a - p[(i + 1) % n]) % m == 2:
                    continue
                incoming += first
                h = (base_shift(p, m, undo_zero) if i == 0 else
                     k + (m - 1 if a == 0 else -1) * places[i])
                if not seen[h] & bit:
                    seen[h] |= bit
                    todo.append(h)
    rows = [[0] * 7 for _ in out]
    witnesses = {}
    classes = {}
    for k, bits in enumerate(seen):
        if bits not in classes:
            ends = [v for j, v in enumerate(labels) if bits & (1 << j)]
            ws = {w for w, _ in ends if w is not None}
            dead = any(stop for _, stop in ends)
            live = any(not stop for _, stop in ends)
            classes[bits] = ws, dead, live
        ws, dead, live = classes[bits]
        f, a = r[k], s[k] - n
        predicted = set(range(max(-(n // m), a - f), min(n // m, a) + 1))
        row = rows[f]
        row[0] += 1
        row[1] += bool(ws)
        row[2] += len(ws) > 1
        row[3] += dead
        row[4] += dead and live
        row[5] += not ws
        row[6] += ws != predicted
        for kind, test in (('missing', not ws), ('wrong', ws != predicted),
                           ('fork', dead and live), ('multi', len(ws) > 1)):
            if test and kind not in witnesses:
                witnesses[kind] = (''.join(map(str, decode(k, m, n))),
                                   ','.join(map(str, sorted(ws))) or '-',
                                   ','.join(map(str, sorted(predicted))) or '-')
    if all(seen):
        assert incoming == sum(out)
    return rows, out, witnesses


def main(undo_zero=-1):
    print('m n far starts near multiple stop both missing wrong legal_steps', flush=True)
    for m in range(4, 8):
        for n in range(3, 9):
            rows, edges, examples = search(m, n, undo_zero)
            for r, row in enumerate(rows):
                print(m, n, r, *row, edges[r])
            for key, example in sorted(examples.items()):
                print('#', m, n, key, *example)
            if (m, n) != (7, 8):
                print(flush=True)


if __name__ == '__main__':
    main()
