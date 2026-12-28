"""A2. Compare all legal greedy choices with unrestricted removal sequences."""
from collections import Counter
from functools import cache
from itertools import combinations_with_replacement, permutations
from pathlib import Path
import json
import sys

FIELDS = ('----',) + tuple(f'{n:04b}' for n in range(16))


@cache
def score(state):
    seen = list(zip(*state))
    zero, one = set(seen[:2]), set(seen[2:])
    return sum(max(seen[:2].count(key), seen[2:].count(key)) for key in zero | one), len(zero | one)


@cache
def outcomes(state, criteria):
    if len(state) == 1:
        return {score(state)[0]}
    choices = [state[:i]+state[i+1:] for i in range(len(state))]
    worst = min(score(c)[:criteria] for c in choices)
    return set().union(*(outcomes(c, criteria) for c in choices if score(c)[:criteria] == worst))


def enumerate_orders(state):
    # Independent: start from a full ordering and test membership in each greedy set.
    groups = [set(), set(), set()]
    for p in set(permutations(state)):
        valid = [True, True, True]
        for i in range(3):
            c = score(p[i+1:])
            for j in range(i, 4):
                alt = score(p[i:j]+p[j+1:])
                if alt[0] < c[0]:
                    valid[1] = False
                if alt < c:
                    valid[2] = False
        for k in range(3):
            if valid[k]:
                groups[k].add(score(p[-1:])[0])
    return groups


def compute():
    groups = {label: Counter() for label in ('all', 'four_varying')}
    examples = {}
    for state in combinations_with_replacement(FIELDS, 4):
        if score(state)[0] < 4:
            continue
        weight = len(set(permutations(state)))
        endings = [outcomes(state, i) for i in range(3)]
        assert endings == enumerate_orders(state)
        assert endings[2] <= endings[1] <= endings[0]
        worst = min(endings[0])
        labels = ['all']
        if all(len(set(v)) > 1 for v in state):
            labels.append('four_varying')
        for label in labels:
            row = groups[label]
            row['eligible'] += weight
            row['unconditional_x'] += weight * (worst == 4)
            for m, tag in ((1,'x'),(2,'x_then_xy')):
                failed = min(endings[m]) > worst
                row[tag+'_forced_gap'] += weight * failed
                row[tag+'_always_full_despite_vulnerability'] += weight * (min(endings[m]) == 4 and worst < 4)
                row[tag+'_tie_sensitive'] += weight * (len(endings[m]) > 1)
                if failed:
                    examples.setdefault(label+'_'+tag, dict(state=list(state), endpoints=[sorted(s) for s in endings]))
    assert groups['all']['eligible'] == 60784
    return dict(counts={k: dict(v) for k,v in groups.items()}, examples=examples)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use normal Python')
    result = compute()
    if sys.argv[1:] == ['--show']:
        print(json.dumps(result, indent=2))
    else:
        assert sys.argv[1:] == [] and result == json.loads(Path(__file__).with_suffix('.json').read_text())
        print('Checked all greedy tie choices by recursion and by full removal order.')
