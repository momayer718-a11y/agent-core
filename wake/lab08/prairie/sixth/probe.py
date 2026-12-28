"""Three different information sets for the same input-choice problem."""
from random import Random
from audit import fixture, send, table
from carry import machine


def subset(graph, x, y):
    # One transition per state and subset. Append largest selected vertex last.
    states = [(x, y, 0)]
    solutions = []
    for mask in range(1, 1 << len(graph)):
        v = mask.bit_length() - 1
        a, b, delta = states[mask ^ (1 << v)]
        a, left = send(graph, a, v)
        b, right = send(graph, b, v)
        delta += right - left
        states.append((a, b, delta))
        if delta:
            solutions.append((mask.bit_count(), mask))
    length, mask = min(solutions, default=(0, 0))
    return dict(tested=len(states), separated=len(solutions), shortest=length, mask=mask)


def hidden(rows):
    for row in rows:
        if row['gate'] == 'in' and int(row['unequal']) and not int(row['first']):
            n, seed = int(row['n']), int(row['seed'])
            g, s, a, b, _ = fixture(n, seed)
            x, l = send(g, s, a)
            y, r = send(g, s, b)
            assert l == r
            yield dict(n=n, seed=seed, **subset(g, x, y))


def prescribe(d, index):
    order = machine(d)[2]
    rng = Random(71000 + d)
    word = []
    while len(word) < 128:
        add = order.copy() if index == 0 else sorted(order)
        if index == 2:
            rng.shuffle(add)
        word.extend(add)
    return word[:128]


def prearranged(d, index, graph, starts):
    word = prescribe(d, index)
    prev = None
    first = []
    rises = [0] * len(word)
    falls = bad = 0
    for x in starts:
        totals = []
        count = 0
        diff = 0
        for j, v in enumerate(word):
            x, right = send(graph, x, v)
            count += right
            totals.append(count)
            if prev is not None:
                delta = count - prev[j]
                rises[j] += int(delta > 0)
                falls += int(delta < 0)
                bad += int(abs(delta) > 1)
                if delta and not diff:
                    diff = j + 1
        if prev is not None:
            first.append(diff)
        prev = totals
    hits = [sum(0 < val <= m for val in first) for m in range(1, 129)]
    return first, dict(d=d, order=index, pairs=len(first), hits=hits[-1],
                       max_rises=max(rises), falls=falls, jumps=bad,
                       excess=max([0] + [count - m for m, count in enumerate(hits, 1)]))


def policy(k):
    """Generator receives only the shared exit bit. Stop externally on a mismatch."""
    h = 1 << (k-1)
    a, b = k, k+1
    lo, hi, offset = 1, h-1, 0
    yield b
    while lo < hi:
        mid = (lo + hi + 1) // 2
        remaining = (h - mid - offset) % (2*h)
        while remaining:
            v = (remaining-1).bit_length()-1 if remaining > 1 else a
            step = (1 << v) + 1 if v != a else 1
            ans = yield v
            yield a if ans else b
            remaining -= step
            offset += step
        ans = yield k-1
        yield a if ans else b
        offset += h+1
        if ans:
            hi = mid-1
        else:
            lo = mid


def feedback(graph, x, y):
    k = len(graph)-2
    mask = (1 << k)-1
    stream = policy(k)
    v = next(stream)
    bad = 0
    for t in range(1, 2 + 2*(k-1)*(k+1)):
        if t % 2 == 0:
            old_x, old_y = mask ^ (x & mask), mask ^ (y & mask)
            step = (1 << v)+1 if v < k else 1
            bad += int(x >> k != 0 or y >> k != 0)
        x, l = send(graph, x, v)
        y, r = send(graph, y, v)
        if t % 2 == 0 and v == k-1:
            bad += int(l != (old_x < (1 << (k-1))) or r != (old_y < (1 << (k-1))))
        if t > 1 and t % 2:
            bad += int(mask ^ x != (old_x + step) & mask or
                       mask ^ y != (old_y + step) & mask)
        if l != r:
            return t, bad
        try:
            v = stream.send(l)
        except StopIteration:
            break
    return 0, bad


def test_all():
    counts, detail, shortest = [], [], []
    for d in range(2, 6):
        graph, _, order, _, _ = machine(d)
        h = 1 << (len(order)-3)
        starts = []
        for z in range(1, h-1):
            _, s, _, _, _ = machine(d, z-1)
            x, l = send(graph, s, 0)
            y, r = send(graph, s, 1)
            assert l == r == 0 and (not starts or starts[-1] == x)
            if not starts:
                starts.append(x)
            starts.append(y)
        columns = []
        for i in range(3):
            first, summary = prearranged(d, i, graph, starts)
            columns.append(first)
            counts.append(summary)
        for z, (x, y) in enumerate(zip(starts, starts[1:]), 1):
            t, errors = feedback(graph, x, y)
            detail.append(dict(d=d, z=z, original=columns[0][z-1], reverse=columns[1][z-1],
                               shuffle=columns[2][z-1], feedback=t, errors=errors))
            if d <= 3:
                shortest.append(dict(d=d, z=z, **subset(graph, x, y)))
    return counts, detail, shortest


if __name__ == '__main__':
    from csv import DictReader
    from pathlib import Path
    with open('audit.csv') as f:
        Path('hidden.csv').write_text(table(hidden(DictReader(f))))
    for file, rows in zip(('counts', 'detail', 'shortest'), test_all(), strict=True):
        Path(file+'.csv').write_text(table(rows))
