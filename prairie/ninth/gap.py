"""Separate the timing of an old deposit from the new one made during the outage."""
from collections import Counter
from fresh import circles, break_once
from trace import selected
from world import ZERO, advance, classify, hit, read, road, table, walk

BASE = 'life ring seed target phase'
FIELDS = 'firstchange result dry wet permanent'


def actual(b, s, skip=-1, change=-1, duration=28):
    x, z, q = s
    nz, k = road(~b if hit(s) else b)[z]
    q = [max(0, t-1) for t in q]
    if k >= 0 and k != skip:
        q[k] = max(q[k], duration if k == change else 28)
    return (x+1)%6, nz, tuple(q)


def finish(b, target, states, ref):
    # These states include the cut or special writes. Subsequent deposits are all ordinary.
    assert max(states[-1][2]) <= 28
    pre, ring = walk(b, 28, target, states[-1])
    code, _ = classify(b, 28, target, ring)
    seq = states[:-1]+pre+ring
    dry = next((t for t, s in enumerate(seq) if not s[2][target]), -1)
    wet = next((t for t, s in enumerate(seq+ring[:1]) if t > dry >= 0 and s[2][target]), -1)
    permanent = -1
    if code in 'RDW':
        permanent = 1+max((t for t, s in enumerate(seq) if not s[2][target]), default=-1)
    diff = -1
    for t in range(len(states)+28):
        s = seq[t] if t < len(seq) else ring[(t-len(seq)) % len(ring)]
        if s[:2] != ref[t][:2]:
            diff = t
            break
    else:
        # After 28 ordinary moves, equal motion necessarily gives equal residual films.
        assert s == ref[t]
    return diff, code, dry, wet, permanent


def inspect(key, b, old, m):
    life, _, _, target = key
    i, a, other = m['phase'], m['edge'], (target-1)%6
    assert a == (target+4)%6 and life == 28 and m['age'] == 12
    base = *key, i
    ref = [break_once(b, 28, target, old, 'paint', i)[0]]
    for t in range(100):
        ref.append(advance(b, 28, ref[-1])[0])
    assert ref[4][2][target] == 0 and ref[32][2][target] == 28
    assert ref[60] == old[(i+1)%len(old)] and len(old) == 24
    assert ref[16][2][a] == 0 and ref[15][2][a] == 1
    assert ref[20][2][other] == 28 and ref[15][:2] == ref[39][:2]
    assert ref[8][0] == ref[32][0] == a
    assert ref[8][1]//4 == ref[32][1]//4 == (a+3)%6
    assert hit(ref[8]) and not hit(ref[32]) and not hit(ref[15]) and hit(ref[39])
    assert hit(ref[40]) and ref[40][0] == target
    cuts, pairs = [], []
    for t in range(61):
        states = ref[:t]+[(*ref[t][:2], ZERO)]
        cuts.append((*base, t, *finish(b, target, states, ref)))
    for u in range(57):
        start = old[(i-12)%len(old)]
        s = actual(b, start, change=a, duration=u)
        for t in range(-11, 1):
            assert s[:2] == old[(i+t)%len(old)][:2]
            s = actual(b, s, skip=target if not t else -1)
        prefix = [s]
        for t in range(1, 20):
            prefix.append(actual(b, prefix[-1]))
        for v in range(57):
            seq = prefix+[actual(b, prefix[-1], change=other, duration=v)]
            for t in range(21, 49):
                seq.append(actual(b, seq[-1]))
            expected = int(21 <= u <= 44 and 20 <= v <= 43)
            pairs.append((*base, u, v, expected, *finish(b, target, seq, ref)))
    return cuts, pairs


def run():
    cases = selected()
    # If the holdout contributes cases, they must be examined separately as well.
    assert not any(int(r['dormant']) for r in read('pulse.csv'))
    samples = {(m['life'], m['ring']): m for m in cases}
    cuts, pairs = [], []
    for key, b, old, _, _ in circles():
        if key[:2] not in samples:
            continue
        c, p = inspect(key, b, old, samples.pop(key[:2]))
        print(key, 'cuts preserving movement and mutual return from tick 32',
              [r[5] for r in c if r[6] == -1 and r[7] == 'R' and r[-1] == 32])
        print(key, Counter((r[7], r[8] == -1, r[9]) for r in p))
        cuts.extend(c)
        pairs.extend(p)
    assert not samples
    table('gap.csv', BASE+' cut '+FIELDS, cuts)
    table('curve.csv', BASE+' A B expected '+FIELDS, pairs)


if __name__ == '__main__':
    run()
