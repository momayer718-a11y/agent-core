"""Summarize paired losses. Print the largest transfer failure."""
import csv
from pathlib import Path
from study import MODES, FIFO, simulate, orders


def rows(name):
    with Path(__file__).with_name(name).open() as f:
        table = csv.reader(f)
        next(table)
        return [list(map(int, row)) for row in table]


fit = rows('fit.csv')
winners = {m: tuple(min(fit, key=lambda r: r[j])[:4]) for j, m in enumerate(MODES, 4)}
data = {(r[0], tuple(r[1:5])): r[5:] for r in rows('test.csv')}
seeds = range(5000, 5256)
for w in dict.fromkeys([FIFO, *winners.values()]):
    print(w, [sum(col) for col in zip(*(data[s, w] for s in seeds))])
old = winners['P']
for j, m in enumerate(MODES):
    for base in [FIFO, winners[m]]:
        diffs = [(data[s, old][j]-data[s, base][j], s) for s in seeds]
        print(m, base, 'win tie lose', *(sum((v > 0)-(v < 0) == k for v, s in diffs)
              for k in (-1, 0, 1)), 'min max', min(diffs), max(diffs))
        if m == 'B':
            seed = max(diffs)[1]
            jobs = orders(seed)
            print(seed, jobs)
            for w in (old, base):
                trace = []
                print(w, simulate(jobs, m, w, trace), trace)
