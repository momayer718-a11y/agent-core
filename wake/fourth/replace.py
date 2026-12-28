"""B. Permanent damage followed by bounded rewriting, with no further observations."""
from collections import Counter
from functools import cache
from itertools import combinations, product
from pathlib import Path
import json
import sys

# Flip a column's two faces together across all histories when needed.
FACES = tuple(f'{n:04b}' for n in range(8))
EMPTY, X = '----', '0011'
ALL = (EMPTY,) + FACES
Y, EITHER = '0101', '0110'
TARGETS = {'task': X, 'origin': '0123'}


def key(state):
    return tuple(sorted(state))


@cache
def know(state, target):
    # Equal faces must imply equal output.
    return all(target[i] == target[j] or any(f[i] != f[j] for f in state)
               for i, j in combinations(range(4), 2))


@cache
def rewrites(state, budget):
    # All writes read the same remaining panel. No side information.
    possible = [s for s in FACES if know(state, s)]
    choices = {}
    for n in range(min(len(state), budget)+1):
        for sites in combinations(range(len(state)), n):
            for values in product(possible, repeat=n):
                next_state = list(state)
                for i, f in zip(sites, values):
                    next_state[i] = f
                after = key(next_state)
                choices.setdefault(after, tuple(zip(sites, values)))
    return tuple(choices.items())


@cache
def win(state, budget, cuts, target):
    if not know(state, target):
        return False
    if cuts == 0:
        return True
    for i in range(len(state)):
        hurt = state[:i]+state[i+1:]
        if not know(hurt, target):
            return False
        if cuts > 1 and not any(win(nxt, budget, cuts-1, target) for nxt, _ in rewrites(hurt, budget)):
            return False
    return True


def certify(state, budget, cuts, target, live=(1, 2, 3, 4)):
    # Preserve actual positions. Test equality of outputs on all indistinguishable inputs.
    tree = []
    for cut in range(len(state)):
        hurt = state[:cut]+state[cut+1:]
        labels = live[:cut]+live[cut+1:]
        assert len(set(zip(*hurt))) == len(set(zip(*hurt, target)))
        moves = []
        if cuts > 1:
            order = sorted(range(len(hurt)), key=hurt.__getitem__)
            step = next(edits for after, edits in rewrites(key(hurt), budget) if win(after, budget, cuts-1, target))
            moves = [(labels[order[i]], face) for i, face in step]
        assert len(moves) <= budget
        after = list(hurt)
        for label, face in moves:
            # Same local input, same replacement even if the hidden origins differ.
            f = {}
            for i, observation in enumerate(zip(*hurt)):
                assert f.setdefault(''.join(observation), face[i]) == face[i]
            after[labels.index(label)] = ''.join(f[''.join(obs)] for obs in zip(*hurt))
        node = dict(remove=live[cut], writes=[list(m) for m in moves])
        if cuts > 1:
            node['next'] = certify(tuple(after), budget, cuts-1, target, labels)
        tree.append(node)
    return tree


def compute():
    weights = Counter(key(t) for t in product(ALL, repeat=4)
                      for _ in range(2**sum(f != EMPTY for f in t)))
    assert len(weights) == 495 and sum(weights.values()) == 17**4
    rows = {}
    for term, target in TARGETS.items():
        for budget in (0, 1, 2):
            by_depth = []
            for d in range(4):
                passing = {q: w for q, w in weights.items() if win(q, budget, d, target)}
                by_depth.append(dict(count=sum(passing.values()),
                                     min_occupied=min((4-q.count(EMPTY) for q in passing), default=None),
                                     no_direct_x=sum(w for q, w in passing.items() if X not in q)))
            rows[f'{term}_{budget}'] = by_depth
    # Independent necessity and sufficiency conditions for the original task at depth three.
    for q in weights:
        assert win(q, 0, 3, X) == (q.count(X) == 4)
        assert win(q, 1, 3, X) == (q.count(X) >= 2)
        enough = all(any(a[i] != a[j] for a in q) for i, j in ((0, 2), (0, 3), (1, 2), (1, 3)))
        robust = all(sum(s[i] != s[j] for s in q) >= 2 for i in (0, 1) for j in (2, 3))
        assert win(q, 2, 3, X) == robust and win(q, 2, 0, X) == enough
    examples = {}
    for state, budget in [((EMPTY, EMPTY, X, X), 1), ((EMPTY, '0001', '0010', '0011'), 2),
                          ((Y, Y, EITHER, EITHER), 2)]:
        assert win(key(state), budget, 3, X)
        examples[' '.join(state)] = dict(budget=budget, tree=certify(state, budget, 3, X))
    assert len(examples) == 3
    return dict(folded=len(weights), total=sum(weights.values()), scores=rows, witnesses=examples)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Use normal Python')
    r = compute()
    if sys.argv[1:] == ['--show']:
        print(json.dumps(r, indent=2))
    else:
        assert sys.argv[1:] == [] and r == json.loads(Path(__file__).with_suffix('.json').read_text())
        print('Verified permanent cuts, rewrite budgets and adaptive witnesses for all 83,521 rules.')
