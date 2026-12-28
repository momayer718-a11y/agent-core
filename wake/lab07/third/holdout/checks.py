"""Holdout verification by fixed physical grids and a second decision comparison."""
from collections import Counter
from copy import deepcopy
from frozen import require
from projection import validate


def check_rows(rows, result):
    validate(rows)
    heights = (16, 19, 21, 25, 27, 31, 27, 24, 21, 17, 16, 12)
    deposits = {'T': (0, 1, 1, 1, 1, 1, 2, 2, 1, 0, 0, 0),
                'C': (0, 1, 1, 1, 1, 2, 2, 1, 0, 0, 0, 0)}
    seen = {}
    for v, g in zip(rows, result['records'], strict=True):
        slot, arm, budget = v['slot'], v['arm'], v['budget']
        require(slot == g['slot'] and (budget, v['repeat'], arm) not in seen, 'order')
        seen[budget, v['repeat'], arm] = v
        x, own, path, closed = 0, Counter(), [], False
        for op, row in zip(v['commands'], v['events'], strict=True):
            ok = op == '0' or (not closed and (op == '3' or
                                          (op in '12' and len(path) < budget)))
            if ok and op in '12':
                step = int(op)*2-3
                x += step
                own[x] += 1
                path.append(step)
            if ok and op == '3':
                closed = True
            prev = deposits[arm][x] if x >= 0 else 0
            value = heights[abs(x)]+10*prev+min(3, own[x])
            require(row == [ok, x, value, budget-len(path), int(closed)], 'response')
        require(path == v['path'] and x == v['x'] and closed and value == v['harvest'], 'seal')
        goal = 6 if arm == 'T' else 5
        far = (goal+budget)//2
        for label, radius in [('reserve', far), ('first_drop', goal+1)]:
            prediction = [1]*radius + [-1]*(radius-goal)
            require(g[label]['exact'] == (path == prediction), 'exact match')
            require(g[label]['path'] == '+'*radius+'-'*(radius-goal), 'rule shape')
    for pair in result['pairs']:
        n, r = pair['budget'], pair['repeat']
        t, c = [seen[n, r, a] for a in 'TC']
        differences = [(j, u, v) for j, (u, v) in enumerate(
            zip(t['path']+[0], c['path']+[0]), 1) if u != v]
        observed = differences[0] if differences else None
        require(pair['reserve']['exact'] == (observed == ((8, 1, -1) if n == 10 else (n, 0, -1))),
                'pair hit')
        require(pair['first_drop']['exact'] == (observed == (7, 1, -1)), 'alternative hit')
    return len(seen)


def reject_corruption(rows):
    bad = {'missing': rows[:-1], 'duplicate': rows[:2]+[rows[1]]+rows[3:],
           'permuted': [rows[1], rows[0], *rows[2:]]}
    for k, v in dict(slot=9, repeat=1, source=5, body=-1, budget=11, arm='T', path=[0],
                     commands='0'+'2'*10+'30', sealed=False, returned=False, harvest=1).items():
        a = deepcopy(rows)
        a[0][k] = v
        bad[k] = a
    a = deepcopy(rows)
    a[0]['events'][0][2] += 1
    bad['wrong_reading'] = a
    for name, data in bad.items():
        try:
            validate(data)
        except ValueError:
            continue
        raise ValueError('unexpectedly accepted '+name)
    return list(bad)
