"""Watch one station. A delay is counted only while both handles are present."""
from itertools import product
from collections import Counter
from functools import cache
import json
from ring import work, follow, canonical


@cache
def event(s, extra):
    start = 0
    while True:
        q, actions = work(s)
        if 0 in actions:
            if not extra:
                return start, q
            extra -= 1
            q, _ = work(s, 0)
        s = q
        start += 1
        if start >= 2_000_000:
            raise RuntimeError('unresolved')


def observe(s, waits, count):
    now = 0
    history = []
    for i in range(count):
        delta, s = event(s, waits[i] if i < len(waits) else 0)
        now += delta
        history.append(now)
        now += 1
    return history, s


def pull(values, i):
    out = list(values)
    k = len(out)
    for dist in range(1, k):
        j = (i+dist) % k
        if out[j]:
            out[j] -= 1
            out[i % k] += 1
            break
    return tuple(out)


def excess(times, k):
    x = [None]*k
    for i in range(len(times)-k, len(times)):
        x[i % k] = times[i]-times[i-1]-2
    return tuple(x)


def patterns(n):
    yield from product(range(2), repeat=8)
    yield (2, 0, 1)
    yield (n, 1, 0, 2)
    yield (0, n+1)


def sample(s, k):
    n = len(s)
    base, _ = observe(s, (), k+1)
    start = excess(base, k)
    if min(start) < 0 or base[-1] != n or base[0] != 0:
        raise ValueError('unexpected settled spacing')
    totals = Counter()
    first = {}
    for w in patterns(n):
        totals['tests'] += 1
        times, end = observe(s, w, len(w)+3*k+1)
        target = start
        pred = base[:k]
        pred = [a-n for a in pred]
        prev = pred.copy()
        lap = pred.copy()
        for i in range(len(times)):
            d = w[i] if i < len(w) else 0
            pred.append(max(pred[-1]+2, pred[-k]+n)+d)
            prev.append(prev[-1]+2+d)
            lap.append(lap[-k]+n+d)
            for _ in range(d):
                target = pull(target, i)
        word = ''.join('1'+'0'*(target[i]+1) for i in range(k))
        physical = follow(end)
        checks = dict(timing=times != pred[k:], prev=times != prev[k:],
                      lap=times != lap[k:], gap=excess(times, k) != target,
                      transient=physical[0] != 0,
                      cycle=physical[2][0] != canonical(word))
        for key, fail in checks.items():
            totals[key] += fail
            if fail and key not in first:
                first[key] = list(w)
    return dict(n=n, s=s, k=k, initial=start, counts=totals, first=first)


def rows():
    for n in range(3, 13):
        count = Counter()
        first = None
        for bits in product('01', repeat=n):
            s = ''.join(bits)
            k = min(s.count('0'), s.count('1'))
            if k == 0:
                continue
            settled = not follow(s)[0]
            if settled and s[-1]+s[0] == '10':
                yield sample(s, k)
            w = (1, 0, 1, 0)
            times, _ = observe(s, w, len(w)+3*k+1)
            bad = [j for j in range(k, len(times))
                   if times[j] != max(times[j-1]+2, times[j-k]+n)+(w[j] if j < len(w) else 0)]
            count['total'] += 1
            count['settled'] += settled
            count['miss'] += bool(bad)
            count['miss_settled'] += bool(bad) and settled
            if bad and not first:
                first = [s, bad[0], times]
        yield dict(n=n, arbitrary=count, first=first)
        event.cache_clear()
        follow.cache_clear()


if __name__ == '__main__':
    for row in rows():
        print(json.dumps(row, separators=(',', ':')))
