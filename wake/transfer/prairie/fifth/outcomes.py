"""Tabulate predeclared outcomes. Read the exact CSV tables only."""
import csv
from collections import Counter
from fractions import Fraction as Q


def tally(name):
    rows = list(csv.DictReader(open(name+'.csv')))
    def outcome(r):
        a, b = int(r['s_exit']), int(r['f_exit'])
        if a < 0 or b > 0:
            return 'wrong'
        return 'pass' if a and b else 'late'
    wins = [r for r in rows if outcome(r)=='pass']
    ranks = Counter(r['ranks'] for r in wins)
    holes = Counter(r['holes'] for r in wins)
    print(name, len(holes), 'of 120 covered, best', ranks.most_common(5))
    for mask in ['all', '2345761', '1234567']:
        subset = [r for r in rows if mask=='all' or r['ranks']==mask]
        print(mask, Counter(map(outcome, subset)))
    if name == 'loaded':
        diffs = []
        for r in rows:
            end = Q(r['s_net'])>=Q(1,4) and Q(r['f_net'])<=-Q(1,4)
            if end != (outcome(r)=='pass'):
                diffs.append((end, r))
        print('endpoint differences', len(diffs), diffs[:1])
        print('uncovered', sorted({r['holes'] for r in rows}-set(holes))[:10])
        print('on regular', next(r for r in rows if r['ranks']=='2345761'))
        print('successful routes per board', Counter(holes.values()))


if __name__ == '__main__':
    for rig in ('step', 'mass', 'ramp', 'loaded', 'wait'):
        tally(rig)
