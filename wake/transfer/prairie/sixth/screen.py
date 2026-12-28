"""Generate the frozen screen. Run in this directory to replace screen.csv."""
import csv
from collections import defaultdict
from fractions import Fraction as Q
from itertools import combinations_with_replacement, combinations
from motion import run, S, F, H, WAIT

TARGET = ((58, 76, 76), (64, 64, 82))


def designs():
    groups = defaultdict(list)
    for tri in combinations_with_replacement(range(58, 83), 3):
        groups[sum(tri), sum(x*x for x in tri)].append(tri)
    print('triples, groups', sum(map(len, groups.values())), len(groups))
    return sorted(pair for group in groups.values() for pair in combinations(group, 2))


def cases(left, right):
    word = tuple(Q(x, 100) for x in left) + tuple(Q(-x, 100) for x in right)
    s, f, ss, ff, sf = [run(word, fs) for fs in ((S,), (F,), (S, S), (F, F), (S, F))]
    reverse = run(tuple(-d for d in word), (S, F))
    copied = run(word[:3] + tuple(-d for d in word[:3]), (S, F))
    return (sum(map(abs, word)) + 6*(H+WAIT),
            dict(S=s, F=f, SS=ss, FF=ff, SF=sf, cut=s+f, reverse=reverse, copy=copied))


def main():
    results = []
    errors = 0
    with open('screen.csv', 'w', newline='') as fp:
        out = csv.writer(fp, lineterminator='\n')
        out.writerow(['positive', 'negative', 'time', 'load', 'item', 'end', 'low', 'high', 'heat'])
        for a, b in designs():
            t, paths = cases(a, b)
            for k, pair in paths.items():
                for i, p in enumerate(pair, 1):
                    out.writerow(['.'.join(map(str, g)) for g in (a, b)] + [t, k, i, *p])
                    if k not in ('SF', 'reverse'):
                        errors += p.end != 0
                    elif k == 'reverse':
                        errors += p != paths['SF'][i-1].flip()
            x, y = (p.end for p in paths['SF'])
            results.append((max(abs(x), abs(y)), a, b, x, y))
            if (a, b) == TARGET:
                print('target', t, paths)
    print('bills, zero, small, pass, control errors', len(results),
          sum(v[0] == 0 for v in results), sum(0 < v[0] < Q(1, 1000) for v in results),
          sum(v[0] >= Q(1, 1000) for v in results), errors)
    print('min, max', min(results), max(results))


if __name__ == '__main__':
    main()
