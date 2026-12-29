"""Can a mask that never changes reproduce the two motions or just the recovery?"""
from collections import Counter, defaultdict
from itertools import product
from world import CAP, canonical, hit, moves, read, road, table, update, walk
from fresh import circles, break_once

COLUMNS = ('life ring seed target phase kind mask keep exact firstbad result dry wet novel '
           'functional same')
WITNESS = 'life ring seed target phase edge facing off on'


def deflect(s, mask):
    x, z, q = s
    return (z//4 == (x+3)%6 and
            (mask[x] == '1' or (mask[x] == 'r' and q[x] > 0)))


def follow(b, life, target, s, mask, mute=False):
    prefix, seen = [], {}
    for t in range(CAP+1):
        if s in seen:
            return prefix[:seen[s]], prefix[seen[s]:]
        if t == CAP:
            break
        x, z, q = s
        seen[s] = t
        prefix.append(s)
        active = deflect(s, mask) and not (mute and x == target)
        nz, k = road(~b if active else b)[z]
        s = ((x+1)%6, nz, update(q, life, k))
    return prefix, ()


def assess(b, life, target, cycle, mask):
    if not cycle:
        return '?'
    if not all(s[2][target] for s in cycle):
        return 'I' if any(s[2][target] for s in cycle) else 'N'
    uses = [s for s in cycle if s[0] == target and hit(s)]
    if not uses:
        return 'W'
    for s in uses:
        pre, ring = follow(b, life, target, s, mask, True)
        if not ring:
            return '?'
        if all(z[2][target] for z in pre+ring):
            return 'D'
    return 'R'


def candidates(target):
    slots = [k for k in range(6) if k != target]
    for bits in product('01', repeat=5):
        mask = ['r']*6
        for k, bit in zip(slots, bits):
            mask[k] = bit
        yield 'all', ''.join(mask)
    for k in slots:
        for bit in '01':
            mask = ['r']*6
            mask[k] = bit
            yield 'single', ''.join(mask)


def compare(key, b, old, i):
    life, _, _, target = key
    state = break_once(b, life, target, old, 'paint', i)[0]
    p, c = walk(b, life, target, state)
    n = len(old)
    normal = list(zip(range(1-n, 1), old[i+1:]+old[:i+1]))
    faulty = list(enumerate(p+c, 1))
    observations = normal+faulty
    vals = defaultdict(dict)
    for t, s in observations:
        x, z, q = s
        if x == target or z//4 != (x+3)%6:
            continue
        for d in (-1, z%4):
            vals[x, d].setdefault(bool(q[x]), t)
    conflicts = [(*key, i, x, d, v[False], v[True])
                 for (x, d), v in sorted(vals.items()) if len(v) == 2]
    answers = []
    for kind, mask in candidates(target):
        tag = *key, i, kind, mask
        errors = [t for t, s in observations if deflect(s, mask) != hit(s)]
        if errors and errors[0] <= 0:
            answers.append((*tag, 0, 0, errors[0], '-', -1, -1, -1, 0, -1))
            continue
        pre, cycle = follow(b, life, target, state, mask)
        exact = int((pre, cycle) == (p, c))
        assert exact == (not errors)
        result = assess(b, life, target, cycle, mask)
        seq = pre+cycle+cycle[:1]
        dry = next((t for t, s in enumerate(seq) if not s[2][target]), -1)
        wet = next((t for t, s in enumerate(seq) if dry >= 0 and t > dry and s[2][target]), -1)
        novel = -1
        if wet >= 0:
            baseline = set(moves(old+old[:1]))
            novel = next((t for t, z in enumerate(moves([old[i]]+seq[:wet+1]))
                          if z not in baseline), -1)
        good = int(novel >= 0 and result == 'R')
        same = int(canonical(cycle) == old) if cycle else -1
        answers.append((*tag, 1, exact, errors[0] if errors else '', result, dry, wet,
                        novel, good, same))
    assert any(r[8] for r in answers if r[5] == 'all') == (not conflicts)
    return answers, conflicts


def run():
    trials = {(int(v['life']), int(v['ring'])): int(v['phase'])
              for v in read('fresh.csv') if v['mode'] == 'paint' and int(v['strict'])}
    assert len(trials) == 82
    tests, conflicts = [], []
    totals = Counter()
    for key, b, old, _, _ in circles():
        if key[:2] not in trials:
            continue
        answers, issues = compare(key, b, old, trials.pop(key[:2]))
        tests.extend(answers)
        conflicts.extend(issues)
        batch = [r for r in answers if r[5] == 'all']
        totals['keep'] += any(r[7] for r in batch)
        totals['same'] += any(r[8] for r in batch)
        totals['function'] += any(r[14] for r in batch)
        totals['direction_conflict'] += any(r[6] >= 0 for r in issues)
    assert not trials
    print(dict(totals), 'unresolved', sum(r[10] == '?' for r in tests))
    table('switch.csv', COLUMNS, tests)
    table('proof.csv', WITNESS, conflicts)


if __name__ == '__main__':
    run()
