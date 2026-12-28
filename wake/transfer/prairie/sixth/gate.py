"""Generate the tolerance grid and the two alarms. Replaces gate.csv."""
from itertools import combinations_with_replacement, product
from fractions import Fraction as Q
import csv
from motion import run, S, F

A = (58, 76, 76, -64, -64, -82)
B = (58, 71, 72, -62, -63, -76)
LINE = Q(3, 10)


def loads():
    slow, fast = [[x*i/80 for i in range(76, 85)] for x in (S, F)]
    for k, grid in [('S', slow), ('F', fast)]:
        for f in grid:
            yield k, (f,)
        for pair in combinations_with_replacement(grid, 2):
            yield k+k, pair
    for pair in product(slow, fast):
        yield 'SF', pair


def touch(paths, line=LINE):
    times = [1 if p.high >= line else 1 + ((line-p.high) / p.end).__ceil__()
             for p in paths if p.high >= line or p.end > 0]
    return min(times, default=0)


def peak(paths, n=8):
    return max(p.high + (n-1)*max(p.end, 0) for p in paths)


def main():
    from collections import Counter
    with open('gate.csv', 'w', newline='') as fp:
        out = csv.writer(fp, lineterminator='\n')
        out.writerow(['bill', 'kind', 'a', 'b', 'first_ever', 'peak8',
                      'end1', 'low1', 'high1', 'heat1', 'end2', 'low2', 'high2', 'heat2'])
        for label, word in [('A', A), ('B', B)]:
            peak_records = {True: [], False: []}
            counts = Counter()
            bad = Counter()
            drift = Counter()
            for k, fs in loads():
                paths = run(tuple(Q(d, 100) for d in word), fs)
                hit = touch(paths)
                top = peak(paths)
                peak_records[k == 'SF'].append((top, k, fs))
                counts[k, hit if hit in range(1, 9) else 0] += 1
                if (top >= LINE) != (k == 'SF'):
                    bad[k] += 1
                if any(p.end for p in paths):
                    drift[k] += 1
                out.writerow([label, k, *fs, *([''] if len(fs) == 1 else []), hit, top,
                              *paths[0], *(paths[1] if len(fs) == 2 else ['']*4)])
            print(label, counts, 'bad', bad, 'nonzero', drift)
            pos = min(peak_records[True])
            neg = max(peak_records[False])
            print(pos, neg, 'gap', float(pos[0]-neg[0]))


if __name__ == '__main__':
    main()
