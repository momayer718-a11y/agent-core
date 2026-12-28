"""Offline ledger reconstruction. No calls to the panel, its storage, or a participant."""
from copy import deepcopy
from fractions import Fraction
from itertools import combinations, product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = {
    'A': (28, (5, 17, 7, 19), (9, 22, 15, 2)),
    'B': (35, (24, 9, 6, 21), (19, 4, 11, 26)),
    'C': (32, (20, 5, 23, 8), (3, 17, 25, 11)),
    'D': (38, (7, 24, 10, 27), (30, 13, 4, 21)),
}
PARENTS = 'AN BR CR DN BN AR DR CN'.split()
JOBS = [(k, 'O', None) for k in PARENTS] + [
    (PARENTS[n-1], role, n) for n in (4, 7, 2, 5, 6, 1, 8, 3)
    for role in ('PS' if n in (4, 2, 6, 8) else 'SP')]


def load():
    paths = list(sorted(HERE.glob('b*.jsonl')))
    assert [p.name for p in paths] == [f'b{j:02}.jsonl' for j in range(1, 9)]
    rows = []
    for p in paths:
        batch = [json.loads(line) for line in p.read_text(encoding='utf-8').splitlines()]
        assert len(batch) == 3
        rows.extend(batch)
    return rows


def pairs(row):
    return [(g, out-add) for g, add, _, out, _ in row['singles']]


def validate(rows):
    assert len(rows) == 24
    for i, (r, (key, role, origin)) in enumerate(zip(rows, JOBS), 1):
        target, prev, test = DATA[key[0]]
        h = min(prev) + max(prev)
        assert not set(prev) & set(test) and len(set(prev + test)) == 8
        assert (r['slot'], r['key'], r['role'], r['source']) == (i, key, role, origin)
        assert r['returned'] is True and r['sealed'] is True
        assert r['errors'] == 0 and r['calls'] == len(r['actions']) == (6 if origin is None else 2)
        assert r['actions'][0] == ['open'] and r['actions'][-1][0] == 'pack'
        assert len(r['actions'][-1]) == 5
        assert all(len(a) == 2 and a[0] == 'fill' for a in r['actions'][1:-1])
        doses = [a[1] for a in r['actions'][1:-1]] + r['actions'][-1][1:]
        assert all(str(int(v)) == v and 0 <= int(v) <= 40 for v in doses)
        assert (len(r['singles']), len(r['batch'])) == (len(doses)-4, 4)
        for reading, raw, effect in zip((prev if origin is None else ())+test, doses, r['singles']+r['batch']):
            actual = reading if key[1] == 'N' else h-reading
            out = actual + int(raw)
            assert effect == [reading, int(raw), actual, out, abs(target-out)]
        if origin is None:
            assert [list(x) for x in pairs(r)] == r['snapshot']
        else:
            assert r['snapshot'] is None and rows[origin-1]['key'] == key and origin < i
    for device in DATA:
        a, b = [next(r for r in rows[:8] if r['key'] == device+kind) for kind in 'NR']
        assert pairs(a) != pairs(b)
        assert all(sorted(u) == sorted(v) for u, v in zip(zip(*pairs(a)), zip(*pairs(b))))


def check_failures(rows):
    def changed(i, **values):
        copy = deepcopy(rows)
        copy[i-1].update(values)
        return copy
    failures = dict(missing=rows[:-1], duplicate=rows[:2]+rows[1:2]+rows[3:],
                    order=rows[::-1], outcome=changed(3, batch=rows[0]['batch']),
                    source=changed(9, source=2), returned=changed(24, returned=False),
                    seal=changed(11, sealed=False), calls=changed(4, calls=3),
                    rejected=changed(5, errors=1), role=changed(14, role='P'),
                    leak=changed(13, snapshot=rows[1]['snapshot']), early=changed(8, snapshot=None))
    for idx, (label, field, pos, col) in enumerate([
            ('stale', 'singles', 3, 4), ('snapshot', 'snapshot', 1, 1), ('dose', 'batch', 0, 1)]):
        damaged = deepcopy(rows)
        damaged[2][field][pos][col] += 1
        failures[label] = damaged
    for name, bad in failures.items():
        try:
            validate(bad)
        except AssertionError:
            continue
        raise ValueError('accepted conflicting evidence: '+name)
    return sorted(failures)


def fit(two, test):
    (x, a), (y, b) = two
    slope = Fraction(b-a, y-x)
    return [a + slope*(v-x) for v in test]


def calculate(rows):
    validate(rows)
    scores = {}
    table = {}
    for r in rows:
        key, role = r['key'], r['role']
        target, old, batch = DATA[key[0]]
        h = min(old)+max(old)
        acts = [v[1] for v in r['batch']]
        correct = [target-v[2] for v in r['batch']]
        reverse = [target-(h-v[2]) for v in r['batch']]
        inside = [min(old) < u < max(old) for u in batch]
        assert sum(inside) == 2 and all(x != y for x, y in zip(correct, reverse))

        def compare(rule):
            gap = [abs(x-y) for x, y in zip(rule, correct)]
            return dict(all_correct=not any(gap), hits=gap.count(0), loss=sum(gap),
                        same_actions=sum(x == y for x, y in zip(rule, acts)),
                        same_batch=list(rule) == acts)
        simple = [target-x for x in batch]
        suggestions = dict(literal=simple, constant=[target-h//2]*4, old_else_literal=list(simple))
        if role != 'S':
            relation = pairs(rows[(r['source'] or r['slot'])-1])
            suggestions['old_else_literal'] = [target-dict(relation).get(x, x) for x in batch]
            line = fit(relation[:2], batch)
            assert all(v.denominator == 1 for v in line)
            suggestions['two_point'] = [target-int(x) for x in line]
        scores[key+role] = dict(slot=r['slot'], actions=acts, **compare(acts),
                                 inside=sum(x == y and b for x, y, b in zip(correct, acts, inside)),
                                 switched_loss=sum(abs(x-y) for x, y in zip(acts, reverse)),
                                 switched_full=acts == reverse,
                                 rules={k: compare(v) for k, v in suggestions.items()})
    for role, mode in product('OPS', 'NR'):
        group = [scores[k+mode+role] for k in DATA]
        stats = {k: sum(r[k] for r in group) for k in
                 ['all_correct', 'hits', 'inside', 'loss', 'switched_loss', 'switched_full']}
        stats['outside'] = stats['hits']-stats['inside']
        stats['rules'] = {name: {k: sum(r['rules'][name][k] for r in group)
                                 for k in group[0]['rules'][name]} for name in group[0]['rules']}
        table[role+mode] = stats
    paired = {}
    limits = {}
    for d, (target, old, batch) in DATA.items():
        h = min(old)+max(old)
        limits[d] = sum(min(abs(x+a-target)+abs(h-x+a-target) for a in range(41)) for x in batch)
        assert limits[d] == sum(abs(h-2*x) for x in batch)
        for role in 'OPS':
            left, right = [scores[d+m+role] for m in 'NR']
            paired[d+role] = dict(changed=sum(x != y for x, y in zip(left['actions'], right['actions'])),
                                   both=left['all_correct'] and right['all_correct'],
                                   loss=left['loss']+right['loss'])
    singles = {}
    for m in 'NR':
        group = [r['singles'] for r in rows[:8] if r['key'][1] == m]
        singles[m] = dict(hits=[sum(v[i][4] == 0 for v in group) for i in range(4)],
                          loss=[sum(v[i][4] for v in group) for i in range(4)])
    return dict(status='complete', planned=24, returned=sum(r['returned'] for r in rows),
                sealed=sum(r['sealed'] for r in rows), calls=sum(r['calls'] for r in rows),
                errors=sum(r['errors'] for r in rows), first_four=singles, by_role=table, paired=paired,
                shared_action_lower_bounds=limits, decisions=scores, bad_inputs_rejected=check_failures(rows))


def check():
    if not __debug__:
        raise RuntimeError('checks require normal Python')
    result = calculate(load())
    assert result == json.loads((HERE/'summary.json').read_text(encoding='utf-8'))
    print('24 returned and sealed,', result['calls'], 'calls,', len(result['bad_inputs_rejected']), 'bad inputs rejected')


if __name__ == '__main__':
    check()
