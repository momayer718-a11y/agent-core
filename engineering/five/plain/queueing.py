"""有限轨迹，单为 (原始到达, 时长, 归属)。"""
from itertools import combinations, product
from collections import Counter

RULES = ('current', 'history', 'uniform')


def delays(jobs, rule):
    last = {}
    out = []
    for _, p, side in jobs:
        if isinstance(rule, tuple):
            length, delay = rule
            d = delay if p == length else 0
        elif rule == 'uniform':
            d = 2
        elif rule in RULES:
            d = 2 * (p >= 5 and (rule == 'current' or last.get(side) == 1))
        else:
            assert rule == 'now'
            d = 0
        last[side] = p
        out.append(d)
    return out


def run(jobs, rule, reverse=False):
    d = delays(jobs, rule)
    sub = [a + w for (a, _, _), w in zip(jobs, d)]
    order = sorted(range(len(jobs)), key=lambda i: (sub[i], -i if reverse else i))
    end = 0
    flow = [0] * len(jobs)
    stats = [[0]*5 for _ in range(2)]  # 总、最大、超时、门外、队内
    for i in order:
        a, p, side = jobs[i]
        start = max(end, sub[i])
        end = start + p
        f = flow[i] = end - a
        s = stats[side]
        s[0] += f
        s[1] = max(s[1], f)
        s[2] += f > 5
        s[3] += d[i]
        s[4] += start - sub[i]
    return flow, stats, end, len(set(sub)) == len(sub)


def compare(base, test):
    f, s, end, _ = base
    g, t, finish, _ = test
    both = all(y[0] < x[0] for x, y in zip(s, t))
    safe = finish <= end and all(y[k] <= x[k] for x, y in zip(s, t) for k in (1, 2))
    intact = all(b <= a for a, b in zip(f, g))
    return both, both and safe, intact, intact and both


def grid():
    for times in combinations(range(1, 13), 3):
        for pair in combinations(range(4), 2):
            sides = [int(i in pair) for i in range(4)]
            for ps in product((1, 5), repeat=4):
                kind = str(ps[0]) if len(set(ps)) == 1 else 'mixed'
                jobs = tuple(zip((0,) + times, ps, sides))
                for rule in RULES:
                    yield (kind, rule), jobs, rule
    for length in range(2, 10):
        for short in range(1, length):
            for delay in range(11):
                yield ('mirror', 'vary'), mirror(length, short), (length, delay)


def mirror(length=5, short=1):
    return ((0,length,0), (1,short,1), (20,length,1), (21,short,0))


def demo():
    return ((0,1,0), (3,1,1)) + tuple((a+10,p,s) for a,p,s in mirror())


def tally():
    counts = Counter()
    for key, jobs, rule in grid():
        b = run(jobs, 'now')
        t = run(jobs, rule)
        flags = compare(b, t)
        if not t[3]:
            flags = tuple(x and y for x,y in zip(flags, compare(b, run(jobs, rule, True))))
        for subset in ('all', 'unique') if t[3] else ('all',):
            for i, v in enumerate((1,) + flags):
                counts[key, subset, i] += v
    return {k: [[counts[k, s, i] for i in range(5)] for s in ('all','unique')]
            for k in sorted({k for k, _, _ in counts})}


if __name__ == '__main__':
    for key, values in tally().items():
        print(key, values)
    for jobs in (mirror(), demo()):
        for r in ('now',) + RULES:
            print(r, run(jobs, r))
