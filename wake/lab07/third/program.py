"""Paired simulations. Every setting reuses each seed's per-generation draws."""
from collections import Counter
from functools import lru_cache
from itertools import product
import json
from random import Random
from field import terrain, flip, walk, pair, require, visible, sign, scan

PAIRS = ('KB', 'KM', 'TC')


@lru_cache(None)
def direction_stream(seed, generation):
    rng = Random(f'line07/{seed}/{generation}')
    return tuple(rng.choice((-1, 1)) for _ in range(10))


def evaluate(s, d, body, n, rule):
    base = terrain(s, d)

    def run(g, h):
        steps = direction_stream(s, g)
        return walk(base, h, body, steps[:n] if g == 1 else steps, rule)

    o = run(1, [])
    k, b, m = run(2, o[0]), run(2, []), run(2, flip(o[0]))
    t, c = run(3, k[0]), run(3, b[0])
    # Fresh runs with the full input force-cleared. Only own landings count.
    e, f = run(3, []), run(3, [])
    require(e == f and scan(base, [], e[0]) == e[1], 'erasure')
    visits = dict(O=o, K=k, B=b, M=m, T=t, C=c, E=e, F=f)
    diffs = {}
    for label in PAIRS:
        u, v = (visits[a] for a in label)
        result = pair(u, v)
        require(not result['early'] and result['kind'] != 'stop', 'timing')
        if rule == 'blind':
            require(u[0] == v[0], 'blind response')
        if result['decision']:
            j = result['decision'] - 1
            a, z = u[1], v[1]
            require(j >= 1 and (a[j] < a[j-1]) != (z[j] < z[j-1]), 'turn')
        diffs[label] = result
    require(not diffs['TC']['decision'] or
            (diffs['KB']['decision'] and visible(k[0]) != visible(b[0])), 'no input change')
    outcomes = {arm: [''.join('+' if step == 1 else '-' for step in p), y[-1]]
                for arm, (p, y) in visits.items()}
    return dict(seed=s, d=d, body=body, initial_budget=n, rule=rule,
                outcomes=outcomes, paired=diffs)


def simulate():
    ledger, summary = [], []
    by_body = {}
    for rule, n, d, body in product(('blind', 'slope'), (3, 10), (5, 6), (-1, 1)):
        totals = Counter()
        times = {label: Counter() for label in PAIRS}
        for s in range(1, 257):
            row = evaluate(s, d, body, n, rule)
            obs = row['outcomes']
            totals['pairs'] += 1
            for label, a in row['paired'].items():
                changed = a['decision'] is not None
                totals[label+'_signal'] += a['signal'] is not None
                totals[label+'_changed'] += changed
                totals[label+'_switch'] += a['switch']
                totals[label+'_yield_diff'] += a['delta'] != 0
                totals[label+'_changed_better'] += changed and a['delta'] > 0
                totals[label+'_changed_worse'] += changed and a['delta'] < 0
                times[label][f"{a['signal']}/{a['decision']}"] += 1
            totals['erased_changed'] += obs['E'] != obs['F']
            totals['T_vs_clear'] += obs['T'][0] != obs['E'][0]
            totals['C_vs_clear'] += obs['C'][0] != obs['F'][0]
            if body == -1:
                by_body[s] = obs
            else:
                for arm, (path, score) in obs.items():
                    reflected = path.translate(str.maketrans('+-', '-+'))
                    require([reflected, score] == by_body[s][arm], 'reflection')
            ledger.append(json.dumps(row, separators=(',', ':')))
        summary.append(dict(rule=rule, initial_budget=n, d=d, body=body,
                            totals=totals, times=times))
    require(len(ledger) == 4096, 'simulation count')
    return summary, '\n'.join(ledger)+'\n'
