"""Trial B. All losses are total regret across eight equally weighted outcomes."""
import csv
import io
import json
from itertools import product
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
RULES = list(product(range(3), repeat=2))


def best(losses):
    return [i for i, x in enumerate(losses) if x == min(losses)]


def price(regret, weights, action):
    return sum(row[a] * (w if s == 0 else 4-w)
               for row, w in zip(regret, weights) for s, a in enumerate(action))


def optimal(regret, weights):
    # For each observation separately, minimize the conditional loss numerator.
    x, y = regret
    i, j = weights  # times reading 0 appears under each of two histories
    costs = [[a*u + b*v for a, b in zip(x, y)] for u, v in [(i, j), (4-i, 4-j)]]
    chosen = tuple(best(r)[0] for r in costs)
    value = sum(map(min, costs))
    # Independent check. Score all nine policies on explicit history-reading pairs.
    pairs = [(h, int(k >= weights[h])) for h in (0, 1) for k in range(4)]
    direct = min((sum(regret[h][rule[s]] for h, s in pairs), rule) for rule in RULES)
    assert (value, chosen) == direct
    return value, chosen


def digits(row):
    return ''.join(map(str, row))


def cases():
    for flat in product(range(4), repeat=6):
        original = [flat[:3], flat[3:]]
        r = [[score-min(row) for score in row] for row in original]
        x, y = map(best, r)
        prior = [i+j for i, j in zip(*r)]
        fixed = best(prior)[0]
        blind = min(prior) * 4
        accurate, literal = optimal(r, (4, 0))
        noise, _ = optimal(r, (2, 2))
        late, _ = optimal(r, (4, 4))
        misread = price(r, (0, 4), literal)
        known, inverse = optimal(r, (0, 4))
        mixed, policy = optimal(r, (3, 1))
        # At decision two the old bit may match, invert or be independent.
        next_values = []
        for mode in ('same', 'flip', 'new'):
            pairs = [(old, old if mode == 'same' else 1-old if mode == 'flip' else fresh)
                     for old, fresh in product((0, 1), repeat=2)]
            next_values.append(2 * min(sum(r[now][rule[old]] for old, now in pairs) for rule in RULES))
        assert set(x).isdisjoint(y) == (accurate < blind)
        assert noise == late == blind and accurate == known == 0
        assert inverse == literal[::-1] and 0 <= mixed <= blind
        assert next_values == [0, 0, blind]
        yield dict(losses=digits(flat), best0=digits(x), best1=digits(y),
                   disjoint=int(set(x).isdisjoint(y)), tie_split=int(x[0] != y[0]),
                   fixed=fixed, blind=blind, early=accurate, irrelevant=noise, late=late,
                   swap_literal=misread, swap_known=known, rule75=digits(policy), risk75=mixed,
                   compromise75=int(bool(set(policy)-set(x)-set(y))),
                   next_same=next_values[0], next_flip=next_values[1], next_new=next_values[2])


def calculate():
    rows = list(cases())
    assert len({r['losses'] for r in rows}) == len(rows) == 4096
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    summary = dict(tables=len(rows), units_per_table=8)
    for name, matches in [
        ('must_switch', lambda r: r['disjoint']),
        ('first_differs', lambda r: r['tie_split']),
        ('false_split', lambda r: r['tie_split'] and not r['disjoint']),
        ('misread_hurts', lambda r: r['swap_literal'] > r['blind']),
        ('misread_ties', lambda r: r['swap_literal'] == r['blind']),
        ('misread_helps', lambda r: r['swap_literal'] < r['blind']),
        ('misread_hurts_despite_overlap', lambda r: not r['disjoint'] and r['swap_literal'] > 0),
        ('gain75', lambda r: r['risk75'] < r['blind']),
        ('no_gain75_disjoint', lambda r: r['disjoint'] and r['risk75'] == r['blind']),
        ('compromise75', lambda r: r['compromise75']),
        ('prior_compromise', lambda r: str(r['fixed']) not in r['best0']+r['best1'])]:
        found = [r['losses'] for r in rows if matches(r)]
        summary[name] = dict(n=len(found), first=found[0] if found else None)
    summary['mean_regret'] = {k: mean(r[k] for r in rows)/8 for k in
                              ['blind', 'early', 'irrelevant', 'late', 'swap_literal', 'swap_known',
                               'risk75', 'next_same', 'next_flip', 'next_new']}
    return out.getvalue(), summary


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('checks require normal Python')
    data, totals = calculate()
    assert data == (HERE/'tables.csv').read_text(encoding='utf-8')
    assert totals == json.loads((HERE/'tables.json').read_text(encoding='utf-8'))
    print(json.dumps(totals, indent=2))
