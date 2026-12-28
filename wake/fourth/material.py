"""Four histories, four persistent positions. All strategies here are program controls."""
from collections import Counter, defaultdict
from functools import cache
from itertools import combinations, permutations, product
from pathlib import Path
import argparse
import json

HERE = Path(__file__).resolve().parent
BITS = tuple(f'{i:04b}' for i in range(16))
EMPTY = '-'
CHOICES = (EMPTY,) + BITS
X = (0, 0, 1, 1)
Y = (0, 1, 0, 1)
PAIRS = tuple(combinations(range(4), 2))
SEPARATES = {s: frozenset((i, j) for i, j in PAIRS if s != EMPTY and s[i] != s[j]) for s in CHOICES}


def by_groups(state):
    groups = defaultdict(list)
    for h in range(4):
        key = tuple(s[h] for s in state if s != EMPTY)
        groups[key].append(h)
    tied = [tuple(k for k, v in hist.items() if v == max(hist.values()))
            for group in groups.values() for hist in [Counter(X[h] for h in group)]]
    return sum(sum(X[h] == best[0] for h in group) for group, best in zip(groups.values(), tied)), len(groups)


def by_pairs(state):
    # A correct subset cannot contain indistinguishable inputs with conflicting targets.
    different = frozenset().union(*(SEPARATES[s] for s in state))
    def most(target):
        two = [(i, j) for i, j in PAIRS if target[i] != target[j] and (i, j) not in different]
        return max(len(sub) for sub in SUBSETS if all(i not in sub or j not in sub for i, j in two))
    return most(X), most(range(4))


SUBSETS = [frozenset(c) for size in range(5) for c in combinations(range(4), size)]


@cache
def scores(state):
    result = by_groups(state)
    assert result == by_pairs(state)
    return result


def less(state, i):
    return state[:i] + state[i+1:]


def targeted(state):
    paths = []
    live = list(range(4))
    for cut in range(3):
        value, _, label, k = min((scores(less(state, i)), s == EMPTY, live[i], i)
                                 for i, s in enumerate(state))
        paths.append((label+1, *value))
        state = less(state, k)
        del live[k]
    return tuple(paths)


def fresh():
    # Original four histories, two equiprobable new values of Y' per history.
    out = {}
    for read in ('empty', 'x', 'xy', 'x_new_y'):
        cells = defaultdict(list)
        for h, new in product(range(4), range(2)):
            obs = {'empty': (), 'x': (X[h],), 'xy': (X[h], Y[h]), 'x_new_y': (X[h], new)}[read]
            cells[obs].append(h)
        out[read] = [sum(max(Counter(target[h] for h in group).values()) for group in cells.values())
                     for target in (X, range(4))]
    return out


def compute():
    rows = defaultdict(Counter)
    missed, first = Counter(), {}
    distributions = Counter()
    for state in product(CHOICES, repeat=4):
        n = sum(s != EMPTY for s in state)
        row = rows[n]
        row['rules'] += 1
        start = scores(state)
        distributions[str(start)] += 1
        if start[0] < 4:
            continue
        row['full_x'] += 1
        row['full_xy'] += start[1] == 4
        singles = [scores((s,)) for s in state]
        path = targeted(state)
        for t, (_, x, xy) in enumerate(path, 1):
            row[f'target{t}_x'] += x == 4
            row[f'target{t}_xy'] += xy == 4
            row[f'target{t}_partial_x'] += x == 3
            row[f'target{t}_different'] += xy > 1
        if max(x for x, _ in singles) < 4:
            row['joint_only'] += 1
            first.setdefault('joint_only', [list(state), list(start)])
        # All 24 orders leave each position last 6 times. Occupied-first leaves a blank if any.
        row['blind_x_paths'] += 6 * sum(x == 4 for x, _ in singles)
        row['active_first_x_paths'] += 6 * sum(x == 4 for x, _ in singles) if n == 4 else 0
        row['blind_different_paths'] += 6 * sum(xy > 1 for _, xy in singles)
        row['active_first_different_paths'] += 6 * sum(xy > 1 for _, xy in singles) if n == 4 else 0
        worst = min(singles)
        assert path[-1][1:] >= worst
        for lab, pred in [('greedy_x_above_min', path[-1][1] > worst[0]),
                          ('greedy_pair_above_min', path[-1][1:] > worst),
                          ('greedy_below_best_blind', path[-1][1] < max(x for x, _ in singles))]:
            missed[lab] += pred
            if pred:
                first.setdefault(lab, [list(state), [list(s) for s in path], list(worst)])
    # Independent counting by all deletion orders, grouped by exact types of the four single sites.
    for n in range(1, 5):
        q = rows[n]
        check = Counter()
        for j in range(n+1):
            check[j] = sum(bits[-1] for bits in permutations([1]*j + [0]*(4-j)))
            assert check[j] == 6*j
            active = [(i < n, i < j) for i in range(4)]
            assert sum(sorted(seq, key=lambda a: not a[0])[-1][1] for seq in permutations(active)) == (6*j if n == 4 else 0)
        assert q['target3_xy'] == 0
    assert sum(r['rules'] for r in rows.values()) == len(CHOICES)**4
    return dict(inputs=['00','01','10','11'], rules=len(CHOICES)**4,
                initial=dict(sorted(distributions.items())), by_occupied={str(k): dict(v) for k, v in rows.items()},
                diagnostics=dict(missed), examples=first, after_clear_out_of_8=fresh())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--show', action='store_true')
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError('Use normal Python')
    result = compute()
    if args.show:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        assert result == json.loads((HERE/'material.json').read_text(encoding='utf-8'))
        print('Verified all 83,521 arrangements by two scoring methods.')
