"""Classify a centred rod without searching schedules. Ranks and sites start at zero."""
from itertools import permutations
import json
from masks import digits, enumerator, strings, targets
from rod import machine, through


def risk(side, boundary, pigment, send, short):
    # side is listed from its external end toward the centre. Rank increases
    # toward the opposite block. Items below boundary should stay on this side.
    stayed = [False]*boundary
    for x in side:
        if x < boundary:
            stayed[x] = True
        elif pigment[x] != send:
            return 2
    incoming_below = []
    count = 0
    for here in stayed:
        incoming_below.append(count)
        count += not here
    larger = -1
    required = int(short)
    for x in reversed(side):
        if x >= boundary:
            required += 1
        elif x > larger:
            if pigment[x] == send and incoming_below[x] >= required:
                return 1
            larger = x
    return 0


def classify(p, colour, centre, b):
    """0 = universal, 1 = mixed, 2 = impossible. Dose applies only on success."""
    n = len(p)
    start = centre + int(colour[p[centre]] != b)
    goal = centre + int(colour[centre] != b)
    left = risk(p[:start], goal, colour, b, start == centre)
    right = risk([n-1-x for x in reversed(p[start:])], n-goal,
                 colour[::-1], 1-b, start != centre)
    dose = sum(x >= goal for x in p[:start]) + sum(x < goal for x in p[start:])
    return max(left, right), dose


def survey(n):
    ps = list(permutations(range(n)))
    for c in strings(n):
        guaranteed = [targets(p, c)[1] for p in ps]
        for j in range(1, n-1):
            oracle = enumerator(c, [int(i in (j-1, j)) for i in range(n-1)])
            passive = list(map(oracle, ps))
            oracle.cache_clear()
            for b in range(2):
                f = machine(c, j, j, b)
                row = dict(n=n, colour=digits(c), j=j+1, b=b, total=len(ps),
                           possible=0, universal=0, verdict_errors=0, dose_errors=0,
                           B=0, C=0, max_B=0, max_C=0, bound_errors=0, first=None)
                for i, p in enumerate(ps):
                    good, jam = f(p, c[p[j]])
                    code, d = classify(p, c, j, b)
                    actual = 2 if not good else int(bool(jam))
                    row['possible'] += bool(good)
                    row['universal'] += not jam
                    row['verdict_errors'] += actual != code
                    dose_bad = bool(good) and good != 1 << d
                    row['dose_errors'] += dose_bad
                    best = good.bit_length()-1
                    violation = False
                    if not jam and good.bit_count() == 1 and best >= 2 and passive[i] & ~good:
                        row['B'] += 1
                        row['max_B'] = max(row['max_B'], best)
                        if not (good & guaranteed[i]):
                            row['C'] += 1
                            row['max_C'] = max(row['max_C'], best)
                        violation = best > n-3
                        row['bound_errors'] += violation
                    if (actual != code or dose_bad or violation) and row['first'] is None:
                        row['first'] = [digits(x+1 for x in p), good, jam, code, d]
                if f.cache_info().currsize >= 2_000_000:
                    raise RuntimeError("unresolved")
                f.cache_clear()
                yield row


def offset(n):
    ps = list(permutations(range(n)))
    row = dict(n=n, offset=0, without_short_run=0, first=None)
    for c in strings(n):
        for j in range(1, n-1):
            for s in range(n):
                if s == j:
                    continue
                for b in range(2):
                    f = machine(c, s, j, b)
                    for p in ps:
                        g, h = f(p, c[p[s]])
                        row['offset'] += 1
                        if (g | h) & 7 == 0:
                            row['without_short_run'] += 1
                            if row['first'] is None:
                                row['first'] = [digits(c), s+1, j+1, b, digits(x+1 for x in p)]
                    f.cache_clear()
    return row


def instance(d):
    a = d//2
    t = d-a
    c = (0,)*t + (1, 1, 0) + (1,)*a
    return c, tuple(range(t+3, d+3)), (t, t+2, t+1), tuple(range(t))


def family(d):
    c, high, centre, low = instance(d)
    j = d//2
    small = d <= 5
    orders = permutations if small else lambda x: [x, x[::-1]]
    row = dict(d=d, method='all' if small else 'static', total=0, errors=0, first=None)
    for h in orders(high):
        for l in orders(low):
            p = h + centre + l
            row['total'] += 1
            valid = classify(p, c, j, 1) == (0, d) and through(p)
            if small:
                actual = machine(c, j, j, 1)
                loose = enumerator(c, [int(i in (j-1, j)) for i in range(len(c)-1)])
                valid &= actual(p, c[p[j]]) == (1 << d, 0)
                valid &= bool(loose(p) & ~(1 << d)) and not (targets(p, c)[1] >> d & 1)
                actual.cache_clear()
                loose.cache_clear()
            else:
                # Triple first high, t+3, t+2. Only t+1 has to precede it.
                x, y, z = h[0], centre[1], centre[2]
                valid &= x > y > z and c[x] == c[z] != c[y]
                valid &= all(u < z for u in l) and centre[0] < z
                # Check bound with an explicit path moving the smallest first.
                from masks import edge_tally
                w = edge_tally(p, c)
                valid &= w[0] == 1 and sum(w[1:]) > d
            if not valid:
                row['errors'] += 1
                if row['first'] is None:
                    row['first'] = list(p)
    return row


def rows():
    for n in range(3, 8):
        yield from survey(n)
        if n <= 6:
            yield offset(n)
    for d in range(2, 66):
        yield family(d)


if __name__ == '__main__':
    for row in rows():
        print(json.dumps(row, separators=(',', ':')))
