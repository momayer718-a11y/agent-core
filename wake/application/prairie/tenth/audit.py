"""Independent reconstruction. No survey modules are imported."""
from collections import Counter
from itertools import combinations, product
from pathlib import Path
import json


def check(condition, info):
    if not condition:
        raise ValueError(info)


def table(stem):
    return map(json.loads, Path(__file__).with_name(stem+'.jsonl').read_text().splitlines())


def binary(a, n):
    return format(a, f'0{n}b')


def smallest(block):
    z = min(block[i:]+block[:i] for i in range(len(block)))
    return z[:(z+z).index(z, 1)]


def gaps(a):
    if '1' not in a:
        return []
    i = a.index('1')
    return sorted(len(run)+1 for run in (a[i+1:]+a[:i]).split('1'))


class World:
    def __init__(self, n):
        self.n = n
        self.on = 1 << (n-1)
        self.mask = (1 << n)-1
        self.ready = [((x >> 1) | ((x & 1) << (n-1))) & ~x for x in range(1 << n)]
        self.forward = [self.exchange(x, self.ready[x]) for x in range(1 << n)]
        self.held = [self.exchange(x, self.ready[x] & ~self.on) for x in range(1 << n)]
        self.summaries = {}

    def exchange(self, x, z):
        other = (2*z & self.mask) | (z >> (self.n-1))
        return x ^ z ^ other

    def summary(self, start):
        n = self.n
        if start not in self.summaries:
            # In a settled orientation one kind of bit is isolated.
            path = []
            x = start
            while x not in self.summaries:
                p = self.ready[x]
                k = min(x.bit_count(), n-x.bit_count())
                if p.bit_count() == k:
                    words, cycle = [], []
                    origin = x
                    while True:
                        words.append(binary(self.ready[x], n))
                        cycle.append(x)
                        x = self.forward[x]
                        if x == origin:
                            break
                        check(len(cycle) <= n, origin)
                    modes = {smallest(''.join(t)) for t in zip(*words)}
                    check(len(modes) == 1, cycle)
                    mode = modes.pop()
                    check(mode.count('1')*n == len(mode)*k, (origin, mode))
                    for v in cycle:
                        self.summaries[v] = (0, len(cycle), mode)
                    break
                path.append(x)
                check(len(path) <= n*n, start)
                x = self.forward[x]
            while path:
                v = path.pop()
                d, p, a = self.summaries[self.forward[v]]
                self.summaries[v] = d+1, p, a
        return self.summaries[start]

    def train(self, state, extra, size):
        # Keep all integer rounds, observing the rod before changing any bits.
        hits = []
        d = 0
        x = state
        delay = list(extra)+[0]*size
        while len(hits) < size:
            if self.ready[x] & self.on:
                if delay[len(hits)]:
                    delay[len(hits)] -= 1
                    x = self.held[x]
                else:
                    hits.append(d)
                    x = self.forward[x]
            else:
                x = self.forward[x]
            d += 1
            check(d < 2_000_000, state)
        return hits, x


def check_ring():
    src = table('ring')
    total = Counter()
    same_n = 0
    for n in range(3, 15):
        w = World(n)
        for ones in range(n+1):
            r = next(src)
            check((r['n'], r['ones']) == (n, ones), r['n'])
            counts, modes, first = Counter(), set(), {}
            out = iter(r['data'])
            for x in range(1 << n):
                if x.bit_count() != ones:
                    continue
                mu, period, old = w.summary(x)
                modes.add(old)
                counts['total'] += 1
                counts['longest'] = max(counts['longest'], mu)
                counts['settled'] += not mu
                counts['stopped'] += old == '0'
                values = []
                if not mu:
                    for i in range(n):
                        bit = w.on >> i
                        if not (w.ready[x] & bit):
                            continue
                        v = w.exchange(x, w.ready[x] ^ bit)
                        lag, _, new = w.summary(v)
                        values.append(new)
                        counts['pulses'] += 1
                        counts['after_lag'] = max(counts['after_lag'], lag)
                        counts['strict'] += old != new
                        counts['all_changed'] += old != new
                        h = old != new and gaps(old) == gaps(new)
                        counts['same_hist'] += h
                        same_n += old != new and gaps(old*(n//len(old))) == gaps(new*(n//len(new)))
                        case = [binary(x, n), i, binary(v, n), old, new]
                        first.setdefault('strict' if old != new else 'unchanged', case)
                        if h:
                            first.setdefault('same_hist', case)
                check(next(out) == [mu, period, old, values], (n, x))
            check(next(out, None) is None and sorted(modes) == r['modes'], (n, ones))
            check(counts == Counter(r['counts']) and first == r['first'], (n, ones, counts, r['counts']))
            for key, value in counts.items():
                if key in ('longest', 'after_lag'):
                    total[key] = max(total[key], value)
                else:
                    total[key] += value
    check(next(src, None) is None, 'extra ring rows')
    print('ring', dict(total), 'same n-round histogram', same_n, flush=True)
    check([total['total'], total['pulses'], total['strict'], same_n] ==
          [32760, 15050, 13340, 2640], total)


def intervals(t, k):
    return tuple(t[-1-((len(t)-1-i) % k)]-t[-2-((len(t)-1-i) % k)]-2 for i in range(k))


def lift(x, i):
    # Raise one height; carry the new lower bound through its flat segment.
    k = len(x)
    g = x[i:]+x[:i]
    h, a = [], 0
    for step in g:
        a += step
        h.append(max(g[0]+1, a))
    y = tuple(h[j]-(h[j-1] if j else h[-1]-sum(g)) for j in range(k))
    return y[-i:]+y[:-i] if i else y


def check_times():
    src = table('timing')
    count, extra = Counter(), Counter()
    for n in range(3, 13):
        w = World(n)
        census = Counter()
        for s in range(1, (1 << n)-1):
            k = min(s.bit_count(), n-s.bit_count())
            stable = w.summary(s)[0] == 0
            t, _ = w.train(s, [1, 0, 1, 0], 4+3*k+1)
            for j in range(k, len(t)):
                check(t[j] == max(t[j-1]+2, t[j-k]+n)+int(j == 2), (n, s, t))
            census['total'] += 1
            census['settled'] += stable
            if not (stable and w.ready[s] & w.on):
                continue
            base = w.train(s, [], k+1)[0]
            a = intervals(base, k)
            check(sum(a) == n-2*k and min(a) >= 0, s)
            first, result = {}, Counter()
            for ds in list(product((0, 1), repeat=8))+[(2, 0, 1), (n, 1, 0, 2), (0, n+1)]:
                t, end = w.train(s, ds, len(ds)+3*k+1)
                hist = {i-k: u-n for i, u in enumerate(base[:-1])}
                hist.update(enumerate(t))
                b = a
                for i, d in enumerate(ds):
                    for _ in range(d):
                        b = lift(b, i % k)
                for j, when in enumerate(t):
                    released = when - (ds[j] if j < len(ds) else 0)
                    c1, c2 = hist[j-1]+2, hist[j-k]+n
                    check(released == max(c1, c2), (n, s, ds, j))
                for key, shift, cost in [('prev', 1, 2), ('lap', k, n)]:
                    if any(when != hist[j-shift]+cost+(ds[j] if j < len(ds) else 0)
                           for j, when in enumerate(t)):
                        result[key] += 1
                        first.setdefault(key, list(ds))
                stable_after, _, actual = w.summary(end)
                word = ''.join('0'*(1+d)+'1' for d in b)
                check(not stable_after and smallest(word) == actual and intervals(t, k) == b,
                      (s, ds, t, b))
                result['tests'] += 1
            r = next(src)
            check((n, binary(s, n), k, a) == (r['n'], r['s'], r['k'], tuple(r['initial'])), s)
            check(result == Counter(r['counts']) and first == r['first'], (s, result, r))
            count.update(result)
        r = next(src)
        check(r['n'] == n and census == Counter(r['arbitrary']) and r['first'] is None, n)
        extra.update(census)
    check(next(src, None) is None, 'extra timing records')
    print('local access', dict(count), dict(extra), flush=True)


def vectors(k, m):
    for div in combinations(range(m+k-1), k-1):
        yield tuple(y-x-1 for x, y in zip((-1,)+div, div+(m+k-1,)))


def rotations(x):
    return {x[j:]+x[:j] for j in range(len(x))}


def check_writing(compiler=None):
    src = table('write')
    totals = Counter()
    for k, m in [(a, b) for a in range(2, 6) for b in range(1, 6)]+[(6, b) for b in (2, 3, 4)]:
        choices = frozenset(vectors(k, m))
        groups = sorted({min(rotations(x)) for x in choices})
        ops = {v: [lift(v, i) for i in range(k)] for v in choices}
        def send(word):
            image = choices
            for i in word:
                image = {ops[x][i] for x in image}
            return image
        # Keep sets of tuples; combine only simultaneous rotations.
        def normal(z):
            return min(tuple(sorted(v[j:]+v[:j] for v in z)) for j in range(k))
        frontier = {normal(choices)}
        seen = set(frontier)
        a, b = {}, {}
        for d in range(2*m+1):
            nxt = set()
            for z in frontier:
                r = min(rotations(z[0]))
                if set(z) <= rotations(r):
                    b.setdefault(r, d)
                    if len(z) == 1:
                        a.setdefault(r, d)
                for i in range(k):
                    y = normal({ops[x][i] for x in z})
                    if y not in seen:
                        nxt.add(y)
            if len(a) == len(groups):
                break
            frontier = nxt
            seen.update(nxt)
        for x in groups:
            row = next(src)
            check((row['k'], row['m'], tuple(row['target'])) == (k, m, x), row)
            check(not row['clipped'] and len(choices) == row['ordered']
                  and len(groups) == row['classes'], row)
            check(a[x] == len(row['phase']) and send(row['phase']) == {x}, row)
            check(b[x] == len(row['rhythm']) and send(row['rhythm']) <= rotations(x), row)
            check(row['no_action'] == (len(groups) == 1) and row['pile'] == (max(x) == m), x)
            peak = x.index(max(x))
            before = row['construction']
            check(before[:m] == [peak]*m, row)
            wrong = len(choices) if send(before) != {x} else 0
            check(wrong == row['failures'], row)
            corrected = before[:m]+list(reversed(before[m:]))
            if compiler is not None:
                check(compiler(x) == tuple(corrected), x)
            check(send(corrected) == {x} and len(corrected) == a[x], row)
            totals['targets'] += 1
            totals['program_runs'] += len(choices)
            totals['missed_targets'] += bool(wrong)
            totals['missed_runs'] += wrong
            totals['discounts'] += b[x] < a[x]
        totals['ordered'] += len(choices)
    check(next(src, None) is None, 'extra write rows')
    print('writing', dict(totals), flush=True)


if __name__ == '__main__':
    check_ring()
    check_times()
    check_writing()
