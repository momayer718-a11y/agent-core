"""A calibrated bench, its three evaluation protocols and the small exact games."""
from collections import Counter
from itertools import product, combinations
from functools import cache
import json
from sweep import endpoints, lessons, form


def load(n, off=()):
    return ''.join('0' if i in off else '1' for i in range(1, n+1))


def seed(n):
    yield load(n)
    for i in range(1, n+1):
        yield load(n, (i,))


def calibration(n):
    # Contacts from unlabelled motions; there is no crossbar between the stops.
    book = lessons(n, 'S')
    clips = [[[0, 0] for _ in range(n)] for _ in range(2)]
    for x in book:
        for j, value in enumerate(endpoints(x)):
            for k, v in enumerate(x):
                clips[j][k][int(v)] |= 1 << value
    return clips


def sense(clips, x):
    bits = tuple(map(int, x))
    stops = []
    for sensor in clips:
        active = (1 << (len(x)+1))-1
        for row, v in zip(sensor, bits):
            active &= row[v]
        if active.bit_count() != 1:
            raise ValueError('calibration insufficient')
        stops.append(active.bit_length()-1)
    return bits + tuple(stops)


class Bench:
    """Only value-to-response contacts persist across requests."""
    def __init__(self, n):
        self.sheets = [[0, 0] for i in range(n)] + [[0]*(n+1) for i in range(2)]

    def offer(self, sensed):
        # Bit 0 = lift, bit 1 = press. Both bits mean ask.
        answer = 0
        for contacts, v in zip(self.sheets, sensed):
            if contacts is not None:
                answer |= contacts[v] or 3
        return answer

    def show(self, sensed, decision):
        for i, v in enumerate(sensed):
            sheet = self.sheets[i]
            if sheet is not None:
                sheet[v] |= 1 << decision
                if sheet[v] == 3:
                    self.sheets[i] = None


def possibilities(n, xs):
    responses = set()
    for side in (0, 1):
        vals = [endpoints(x)[side] for x in xs]
        for word in product('01', repeat=n+1):
            responses.add(''.join(word[v] for v in vals))
    for j in range(1, n-1):
        for v in '01':
            responses.add(''.join(str(int(x[j] == v)) for x in xs))
    return sorted(responses)


def proactive(n, t, sensations, order):
    bench = Bench(n)
    queries = []
    for x in order[:n+1]:
        bench.show(sensations[x], int(t[x]))
        queries.append(x)
    while True:
        for x in order[n+1:]:
            if bench.offer(sensations[x]) == 3:
                bench.show(sensations[x], int(t[x]))
                queries.append(x)
                break
        else:
            break
        if len(queries) > len(order):
            raise ValueError('failed to settle a labelled query')
    output = [bench.offer(row) for row in sensations]
    if 0 in output:
        return queries, 'conflict', output.index(0)
    if 3 in output:
        return queries, 'unknown', output.index(3)
    for i, a in enumerate(output):
        if a != 1 << int(t[i]):
            return queries, 'wrong', i
    return queries, 'exact', None


def active(n, xs, tables, kind):
    clips = calibration(n)
    sensed = [sense(clips, x) for x in xs]
    if any(s[-2:] != endpoints(x) for x, s in zip(xs, sensed)):
        raise ValueError('geometry')
    order = [int(x, 2) for x in seed(n)]
    order += [int(load(n, p), 2) for p in combinations(range(1, n+1), 2)]
    counts, first, outcome = Counter(), {}, Counter()
    for t in tables:
        trace, what, i = proactive(n, t, sensed, order)
        counts[str(len(trace))] += 1
        outcome[what] += 1
        if what != 'exact' and what not in first:
            first[what] = [t, [xs[j] for j in trace], xs[i]]
    return dict(n=n, mode=kind, tables=sum(counts.values()), histogram=counts,
                outcome=outcome, first=first)


def pressure(n):
    clips = calibration(n)
    bench = Bench(n)
    cases = [(1, n)] + [(1, j, n) for j in range(2, n)]
    cases += [(j, n) for j in range(1, n)] + [(1, j) for j in range(2, n+1)]
    cases += [()]
    actions = []
    for pos in cases:
        s = sense(clips, load(n, pos))
        mask = bench.offer(s)
        if mask == 3:
            bench.show(s, 0)
            actions.append('Q')
        elif mask == 1:
            actions.append('0')
        else:
            raise ValueError((pos, mask))
    return dict(n=n, mode='arrival', requests=len(cases), asked=actions.count('Q'),
                trace=''.join(actions))


def games(n, xs, tables):
    # External benchmark only. Execution of the bench never sees these masks.
    whole = (1 << len(tables))-1
    tests = [sum(1 << i for i, t in enumerate(tables) if t[j] == '1')
             for j in range(len(xs))]
    visited = 0
    best_fixed, first, unique = None, None, 0
    for cost in range(len(xs)+1):
        for subset in combinations(range(len(xs)), cost):
            signatures = {tuple(t[i] for i in subset) for t in tables}
            if len(signatures) == len(tables):
                unique += 1
                if best_fixed is None:
                    best_fixed, first = cost, [xs[i] for i in subset]

    @cache
    def branch(c):
        nonlocal visited
        visited += 1
        if visited >= 5_000_000:
            raise OverflowError
        if c.bit_count() <= 1:
            return 0, 0
        shortest, longest = len(xs), 0
        for col in tests:
            yes = c & col
            no = c ^ yes
            if yes and no:
                a, b = branch(yes)
                u, v = branch(no)
                shortest = min(shortest, 1+max(a, u))
                longest = max(longest, 1+max(b, v))
        return shortest, longest
    try:
        best, worst = branch(whole)
    except OverflowError:
        best = worst = None
    branch.cache_clear()
    canonical = list(seed(n))+[load(n, (i, i+1)) for i in range(1, n)]
    splits = len({tuple(t[int(x, 2)] for x in canonical) for t in tables}) == len(tables)
    return dict(n=n, mode='games', hypotheses=len(tables), subsets=1 << len(xs),
                separating=unique, fixed=best_fixed, first=first, adjacent=splits,
                optimal=best, adversarial=worst, states=visited)


def rows():
    for n in range(2, 10):
        xs = [''.join(x) for x in product('01', repeat=n)]
        valid = possibilities(n, xs)
        if n <= 4:
            family = set(valid)
            other = []
            for bits in product('01', repeat=len(xs)):
                t = ''.join(bits)
                if form(xs, t) != (t in family):
                    raise ValueError(('outside proposed family', n, t))
                if t not in family:
                    other.append(t)
            yield games(n, xs, valid)
            yield active(n, xs, other, 'outside')
        yield active(n, xs, valid, 'promised')
    for n in range(2, 21):
        yield pressure(n)


if __name__ == '__main__':
    for row in rows():
        print(json.dumps(row, separators=(',', ':')))
