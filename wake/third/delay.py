"""Two independent solutions for a two-world feedback policy with delayed local readings."""
from collections import Counter
from itertools import accumulate, product
from pathlib import Path
from random import Random
import json

HERE = Path(__file__).resolve().parent


def tree(ground, inputs, limit):
    # At a shared prefix, either the histories are distinguishable or the same action is required.
    old = [Counter(accumulate(p)) for p in inputs]

    def visit(x, counts, depth, first):
        values = [ground[abs(x)] + 10*min(3, h[x]) + min(3, counts[x]) for h in old]
        if first is None and values[0] != values[1]:
            first = depth
        separate = list(values)
        joint = [sum(values)] * (limit+1)
        if depth < limit:
            for step in (-1, 1):
                counts[x+step] += 1
                each, shared = visit(x+step, counts, depth+1, first)
                counts[x+step] -= 1
                separate = list(map(max, separate, each))
                joint = list(map(max, joint, shared))
        if first is not None:
            for lag in range(depth-first+1):
                joint[lag] = sum(separate)
        return separate, joint
    return visit(0, Counter(), 0, None)


def schedules(ground, inputs, limit):
    # Enumerate fixed paths first. A pair may diverge only after a common prefix reveals a difference.
    old = [[sum(steps[:j]) for j in range(1, len(steps)+1)] for steps in inputs]
    scores = [{}, {}]
    histories = {}
    for length in range(limit+1):
        for seq in product((-1, 1), repeat=length):
            loc = (0,) + tuple(sum(seq[:n]) for n in range(1, length+1))
            key = ''.join('+' if s == 1 else '-' for s in seq)
            histories[key] = next((j for j, p in enumerate(loc)
                                   if min(old[0].count(p), 3) != min(old[1].count(p), 3)), None)
            x = loc[-1]
            for side in (0, 1):
                scores[side][key] = (ground[abs(x)] + min(loc[1:].count(x), 3)
                                     + 10*min(old[side].count(x), 3))
    left, right = scores
    baseline, fixed = max((left[p]+right[p], p) for p in left)
    best = [baseline]*(limit+1)
    witness = [[fixed, fixed] for _ in best]
    # Discard pairs that cannot improve on the best fixed route, even with full knowledge.
    by_score = sorted(right, key=right.get, reverse=True)
    for a in left:
        if histories[a] is None:
            continue
        for b in by_score:
            score = left[a]+right[b]
            if score <= baseline:
                break
            common = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
            for lag in range(common-histories[a]+1):
                if score > best[lag]:
                    best[lag] = score
                    witness[lag] = [a, b]
    return dict(upper=[max(v.values()) for v in scores], fixed=baseline,
                feedback=best, witnesses=witness, paths=len(left))


def calculate():
    out = {}
    d = HERE.parent/'lab07/third'
    rows = [json.loads(line) for f in sorted(d.glob('batch*.jsonl'))
            for line in f.read_text(encoding='utf-8').splitlines()]
    for seed in (307, 419, 523, 631):
        people = {r['arm']: r for r in rows if r['s'] == seed}
        inputs = [people[a]['path'] for a in 'KB']
        for n in ([9, 10, 11] if seed == 307 else [10]):
            rng = Random(seed)
            ground = [30-3*abs(x-people['O']['d'])+rng.randint(-1, 1) for x in range(n+1)]
            each, combined = tree(ground, inputs, n)
            pairs = schedules(ground, inputs, n)
            assert pairs['upper'] == each and pairs['feedback'] == combined
            assert combined == sorted(combined, reverse=True) and combined[-1] == pairs['fixed']
            # Additional comparison after the first result. Same-policy path deadline,
            # as distinct from the latest time the full optimal reward is attainable.
            if seed == 307:
                held = {(r['repeat'], r['arm']): r for f in (d/'holdout').glob('batch*.jsonl')
                        for r in map(json.loads, f.read_text(encoding='utf-8').splitlines())
                        if r['budget'] == n}
                pairs['observed'] = []
                for rep in (1, 2):
                    a, b = [held[rep, arm] for arm in 'TC']
                    k = next(j for j, (u, v) in enumerate(zip(a['path']+[0], b['path']+[0])) if u != v)
                    t = next(j for j in range(k+1) if a['readings'][j] != b['readings'][j])
                    pairs['observed'].append(dict(repeat=rep, first_read=t, split=k+1,
                                                  score=a['harvest']+b['harvest'], max_lag=k-t))
                pairs['max_lag_for_optimum'] = max(j for j, v in enumerate(combined) if v == sum(each))
            out[f'{seed}/{n}'] = pairs
    return out


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks require normal Python')
    assert calculate() == json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))
    print('Two algorithms agree for all delayed observations.')
