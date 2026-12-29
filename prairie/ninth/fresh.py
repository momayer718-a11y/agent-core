"""Apply the two single faults, then test individual deposits in the strongest cases."""
from collections import Counter
from world import (advance, after_contact, canonical, classify, hit, masks, read, table, walk)
from counter import prior_fault
from replay import break_once, faults, FIELDS, observe, status, summarize

MARKS = ('life ring seed target phase heavy light age edge normaluses onset rewet '
         'matched firstdiff result offclock dormant')


def circles(name='scan.csv'):
    seen = set()
    for row in read(name):
        life, key, seed, target, count, h, l, j, period = map(int, row.values())
        a, b = masks(seed)
        start = after_contact(a, b, life, h, l, j, target)
        pre, tail = walk(b, life, target, start)
        assert len(tail) == period and all(s[2][target] for s in pre+tail)
        ring = canonical(tail)
        assert classify(b, life, target, ring)[0] == 'R'
        identity = life, seed, target, ring
        assert identity not in seen
        seen.add(identity)
        yield (life, key, seed, target), b, ring, h, l


def test_mark(key, b, old, h, l, i, wet):
    life, _, _, target = key
    n = len(old)
    at = lambda j: old[j % n]
    one = break_once(b, life, target, old, 'paint', i)[0]
    s = one
    onset = -1
    for t in range(1, wet+1):
        s = advance(b, life, s)[0]
        if s[:2] != at(i+t+1)[:2]:
            onset = t
            break
    assert onset >= 1
    for age in range(1, life):
        _, edge, _ = advance(b, life, at(i-age))
        if edge < 0 or edge == target:
            continue
        uses = 0
        for time in range(1, life+1):
            v = at(i-age+time)
            uses += int(v[0] == edge and hit(v))
            if advance(b, life, v)[1] == edge:
                break
        reg, joint, early = prior_fault(b, life, target, old, i, age, edge, 'omit')
        tag = *key, i, h, l, age, edge, uses, onset, wet
        if reg is None:
            assert uses
            yield (*tag, 0, early, '-', 0, 0)
            continue
        if not uses:
            v = reg
            for t in range(life):
                assert v[:2] == at(i+1+t)[:2]
                v = advance(b, life, v)[0]
            assert v == at(i+1+life)
        s, d = one, joint
        first, offclock = -1, 0
        for t in range(1, life+1):
            if s == d:
                break
            assert s[:2] == d[:2]
            if hit(s) != hit(d):
                assert hit(s) and s[0] == edge
                first = t
                offclock = int(not hit(at(i+t)))
                break
            s, d = advance(b, life, s)[0], advance(b, life, d)[0]
        if first < 0:
            assert s == d
        code = status(b, life, target, joint)
        special = int(not uses and onset < first <= wet and code in ('N', 'W', 'I'))
        yield (*tag, 1, first, code, offclock, special)


def study():
    events, checks = [], []
    for key, b, old, h, l in circles():
        for kind, i in faults(b, key[0], key[-1], old):
            rec = observe(key, b, old, kind, i)
            events.append(rec)
            if kind == 'paint' and rec[-1]:
                checks.extend(test_mark(key, b, old, h, l, i, rec[10]))
    return events, checks


if __name__ == '__main__':
    records, checks = study()
    table('fresh.csv', FIELDS, records)
    table('marks.csv', MARKS, checks)
    summarize(records)
    print('Individual tests, dormant marks:', len(checks), sum(r[-1] for r in checks))
