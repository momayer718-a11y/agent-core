"""Scoring fixed before viewing any completed pair."""
from itertools import combinations
from projection import grade
from frozen import EXPECTED, DROP, fork, require, encode, decode


def summary_for(items, rule):
    return dict(n=len(items), exact=sum(x[rule]['exact'] for x in items),
                **{k: sum(x[rule]['matches'][k] for x in items)
                   for k in ('turn', 'stop', 'x', 'harvest')})


def pairs_for(rows):
    index = {(r['budget'], r['repeat'], r['arm']): r for r in rows}
    out = []
    for n in (9, 10, 11):
        for r in (1, 2):
            if not all((n, r, arm) in index for arm in 'TC'):
                continue
            t, c = (index[n, r, arm] for arm in 'TC')
            a, b = encode(t['path']), encode(c['path'])
            observed = fork(a, b)
            end = len(a) if a == b else observed['decision']-1
            signal = next((i for i in range(end+1) if t['readings'][i] != c['readings'][i]), None)
            row = dict(budget=n, repeat=r, slots=[t['slot'], c['slot']],
                       observed=observed, signal=signal,
                       available=signal is not None and signal < n)
            for label, pred in [('reserve', EXPECTED[n]), ('first_drop', DROP)]:
                expected = fork(pred['T'], pred['C'])
                row[label] = dict(predicted=expected, exact=expected == observed,
                                  kind_only=expected['kind'] == observed['kind'],
                                  both_paths=(a, b) == (pred['T'], pred['C']))
            out.append(row)
    return out


def contrast(a, b):
    diff = fork(a['path'], b['path'])
    return dict(slots=[a['slot'], b['slot']], changed=a['path'] != b['path'],
                first_difference=diff, values={k: [a[k], b[k]]
                for k in ('turn', 'stop', 'x', 'harvest')})


def analyze(rows):
    grades = list(map(grade, rows))
    index = {(r['budget'], r['repeat'], r['arm']): r for r in grades}
    pairs = pairs_for(rows)
    require(len(index) == 12 and len(pairs) == 6, 'pairing')
    rules = {}
    for name in ('reserve', 'first_drop'):
        stats = summary_for(grades, name)
        stats['pair_exact'] = sum(p[name]['exact'] for p in pairs)
        stats['pair_kind'] = sum(p[name]['kind_only'] for p in pairs)
        stats['pair_both_paths'] = sum(p[name]['both_paths'] for p in pairs)
        stats['per_budget'] = {}
        for n in (9, 10, 11):
            per = summary_for([g for g in grades if g['budget'] == n], name)
            per['pair_exact'] = sum(p[name]['exact'] for p in pairs if p['budget'] == n)
            per['pair_both_paths'] = sum(p[name]['both_paths'] for p in pairs if p['budget'] == n)
            stats['per_budget'][str(n)] = per
        rules[name] = stats
    twins, changes = [], []
    for arm in 'TC':
        for n in (9, 10, 11):
            u, v = (index[n, r, arm] for r in (1, 2))
            twins.append(dict(arm=arm, budget=n, exact_hits=sum(x['reserve']['exact'] for x in (u, v)),
                              **contrast(u, v)))
        for r in (1, 2):
            for n, m in combinations((9, 10, 11), 2):
                a, b = index[n, r, arm], index[m, r, arm]
                obs = contrast(a, b)
                expected = EXPECTED[n][arm] != EXPECTED[m][arm]
                changes.append(dict(arm=arm, repeat=r, budgets=[n, m], expected_change=expected,
                                    change_hit=expected == obs['changed'], **obs))
    return dict(records=grades, rules=rules, pairs=pairs, twins=twins, changes=changes,
                twin_matches=sum(not v['changed'] for v in twins),
                change_hits=sum(v['change_hit'] for v in changes))
