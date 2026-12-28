"""Read only. Independently simulate every cell, and replay the generator."""
import csv
import random
from itertools import product
from multiprocessing import Pool
from pathlib import Path
import study

BASE = Path(__file__).resolve().parent
MODES = ['P', '-', 'PB', 'B']
RULES = [x for x in product(range(-2, 3), repeat=4) if 1 in map(abs, x)]
TRAIN = range(1000, 1096)
TEST = range(5000, 5256)


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def make(seed):
    r = random.Random(seed)
    return [(r.randrange(80), r.randrange(1, 9), r.randrange(21), r.randrange(4))
            for _ in range(32)]


def cost(jobs, m, w):
    # One queue per color. Only compare the four heads after local sorting.
    a, b, c, d = w
    ends = [None]*32
    left = [job[1] for job in jobs]
    stream = sorted((r, i) for i, (r, *_) in enumerate(jobs))
    slots = [[] for _ in range(4)]
    t = 0
    while stream or any(slots):
        while stream and stream[0][0] <= t:
            _, i = stream.pop(0)
            slots[jobs[i][3]].append(i)
        if not any(slots):
            t += 1
            continue
        heads = []
        for k, line in enumerate(slots):
            if line:
                ranks = []
                for i in line:
                    r, p, s, _ = jobs[i]
                    ranks.append((a*left[i]+b*(r+p+s-t)+c*(t-r)+d*len(line), i))
                ranks.sort()
                heads.append((ranks[0], k, ranks))
        _, k, ranks = min(heads)
        group = [i for _, i in ranks[:3 if m in ('B', 'PB') else 1]]
        ticks = 1 if m in ('P', 'PB') else max(map(left.__getitem__, group))
        t += ticks
        for i in group:
            left[i] = max(0, left[i]-ticks)
            if not left[i]:
                slots[k].remove(i)
                ends[i] = t
    return sum(max(0, end-r-p-s) for end, (r, p, s, _) in zip(ends, jobs))


def verify_rule(w):
    totals = [0]*4
    for seed in TRAIN:
        jobs = SAMPLES[seed]
        for j, mode in enumerate(MODES):
            v = cost(jobs, mode, w)
            check(v == study.simulate(jobs, mode, w), (seed, mode, w))
            totals[j] += v
    return totals


SAMPLES = {i: make(i) for i in [*TRAIN, *TEST]}


def read(name, header):
    with (BASE/name).open() as f:
        rows = csv.reader(f)
        check(next(rows) == header+MODES, name)
        return [list(map(int, row)) for row in rows]


def main():
    check(all(study.orders(i) == jobs for i, jobs in SAMPLES.items()), 'inputs')
    check(RULES == study.RULES, 'rules')
    fit = read('fit.csv', list('abcd'))
    check([row[:4] for row in fit] == list(map(list, RULES)), 'coverage')
    with Pool(4) as pool:
        check(pool.map(verify_rule, RULES) == [row[4:] for row in fit], 'fit')
    rules = [(0, 0, -1, 0)]
    for j in range(4, 8):
        best = min(row[j] for row in fit)
        tied = [tuple(row[:4]) for row in fit if row[j] == best]
        print(MODES[j-4], best, tied)
        rules.extend(tied)
    expected = []
    for seed in TEST:
        jobs = SAMPLES[seed]
        for w in dict.fromkeys(rules):
            vals = [cost(jobs, m, w) for m in MODES]
            check(vals == [study.simulate(jobs, m, w) for m in MODES], (seed, w))
            expected.append([seed, *w, *vals])
    check(expected == read('test.csv', ['seed', *'abcd']), 'holdout')
    print('Verified', len(fit), 'rules,', len(expected), 'holdout rows')


if __name__ == '__main__':
    main()
