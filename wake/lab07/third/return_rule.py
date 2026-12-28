"""Post-hoc rules evaluated on the same inputs. No fresh visitors."""
from collections import Counter
from random import Random
from field import MAPS, terrain, require, first, sign
from seats import setup
from independent import series


def run(row, h, budget, mode='reserve'):
    s, d, body = row['s'], row['d'], row['body']
    rng = Random(s)
    ground = [30-3*abs(i-d)+rng.randint(-1, 1) for i in range(13)]
    require(tuple(ground[:11]) == terrain(s, d), 'terrain extension')
    steps = []
    best, goal = None, 0
    while len(steps) < budget:
        values = series(ground, h, steps)
        x, y = len(steps), values[-1]
        if mode == 'first_drop':
            if x and y < values[-2]:
                steps.append(-body)
                break
        else:
            if best is None or y >= best:
                best, goal = y, x
            if budget-x < 2+x-goal:
                steps.extend([-body]*(x-goal))
                break
        steps.append(body)
    require(len(steps) <= budget, 'return budget')
    return dict(path=steps, harvest=series(ground, h, steps)[-1])


def decide(p, q):
    cut = first([*p, 0], [*q, 0])
    return dict(decision=None if cut is None else cut+1,
                kind='same' if cut is None else 'stop' if cut == min(len(p), len(q))
                else 'opposite')


def evaluate(prior):
    counts = {name: Counter() for name in ('O', 'middle', 'third')}
    records, pairs = [], []
    group = {}
    for i, v in prior.items():
        stage = 'O' if v['arm'] == 'O' else 'middle' if v['arm'] in 'KMB' else 'third'
        h = setup(i, prior)[1]
        group[v['s'], v['arm']] = v, h
        row = dict(slot=i, stage=stage)
        counts[stage]['n'] += 1
        for mode in ('reserve', 'first_drop', 'erased'):
            a = run(v, h if mode != 'erased' else [], v['budget'], mode)
            row[mode] = dict(**a, **decide(v['path'], a['path']))
            counts[stage][mode] += v['path'] == a['path']
        counts[stage]['reserve_changes_on_clear'] += row['reserve']['path'] != row['erased']['path']
        records.append(row)
    for s in MAPS:
        for budget in range(8, 13):
            t, c = [run(*group[s, a], budget) for a in 'TC']
            e, f = [run(group[s, a][0], [], budget) for a in 'TC']
            require(e == f, 'cleared pair')
            pairs.append(dict(seed=s, budget=budget, T=t, C=c, cleared=e,
                              **decide(t['path'], c['path'])))
    return dict(counts=counts, records=records, pairs=pairs)
