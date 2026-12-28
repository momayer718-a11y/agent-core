"""Post-hoc identifiability check from actual weights. No extra operator or device run."""
from itertools import combinations
from pathlib import Path
import json
from verify import DATA, load, pairs, validate


def check(rows):
    validate(rows)
    result = {}
    for original in rows[:8]:
        key = original['key']
        target, _, test = DATA[key[0]]
        prior = pairs(original)
        x, y = prior[0]
        # Restricted family: identity or reflection. None of the original readings is a midpoint.
        def rule(z):
            return z if x == y else x+y-z

        assert all(rule(a) == b for a, b in prior)
        exact = [target-rule(t) for t in test]
        observed = [r for r in rows if r['key'] == key and r['role'] in 'OP']
        assert len(observed) == 2 and all([v[1] for v in r['batch']] == exact for r in observed)
        # Cross-multiply instead of fitting a floating point line.
        count = 0
        for (a, u), (b, v) in combinations(prior, 2):
            assert a != b and all((rule(t)-u)*(b-a) == (v-u)*(t-a) for t in test)
            count += 1
        lo, hi = min(v for _, v in prior), max(v for _, v in prior)

        def saturated(z):
            return sorted([lo, rule(z), hi])[1]

        assert all(saturated(a) == b for a, b in prior)
        other = [target-saturated(t) for t in test]
        assert all(0 <= c <= 40 for c in exact+other)
        gap = [abs(a-b) for a, b in zip(exact, other)]
        assert all((v > 0) == (not lo <= d <= hi) for v, d in zip(gap, test))
        result[key] = dict(pairs=count, original=exact, clipped=other, gap=gap)
    return dict(worlds=result, fits=sum(r['pairs'] for r in result.values()),
                different=sum(v > 0 for r in result.values() for v in r['gap']),
                total=sum(sum(r['gap']) for r in result.values()))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks require normal Python')
    data = check(load())
    assert data == json.loads(Path(__file__).with_suffix('.json').read_text(encoding='utf-8'))
    print(data['fits'], 'two-point fits,', data['different'], 'actions change,', data['total'], 'ml')
