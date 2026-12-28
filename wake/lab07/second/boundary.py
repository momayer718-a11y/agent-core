"""Post-main exhaustive check. Recount landings directly, without the main walker."""
from collections import Counter
from itertools import product, accumulate
import json
from field import require


def near(d, source, first, show):
    old = list(accumulate(source))
    x = 0
    own, steps, scores = [], [], []
    direction = first
    while True:
        marks = own if len(own) < show else old + own
        height = 20 - 2 * min(abs(x+d), abs(x-d))
        adjacent = sum(abs(p-x) == 1 for p in marks)
        scores.append(height + min(12, 3 * marks.count(x)) + min(4, adjacent))
        if len(steps) == 12:
            return steps, scores
        if len(scores) > 1 and scores[-2] > scores[-1]:
            direction = -direction
        steps.append(direction)
        x += direction
        own.append(x)


def difference(left, right):
    (p, a), (q, b) = left, right
    action = next((i for i in range(12) if p[i] != q[i]), 12)
    t = next((i for i in range(action+1) if a[i] != b[i]), None)
    require(action == 12 or t is not None, 'early move')
    return dict(signal=t, action=action+1 if action < 12 else None,
                end=[sum(p), sum(q)], delta=a[-1]-b[-1])


def trial(d, length, signs, kshow, tshow):
    origin, middle, third = signs
    k = near(d, [origin]*length, middle, kshow)
    b = near(d, [], middle, kshow)
    t = near(d, k[0], third, tshow)
    c = near(d, b[0], third, tshow)
    return k, b, t, c


def sweep(ledger):
    stats, lines, lookup = {}, [], {}
    for d, length in product(range(4, 8), range(3, 8)):
        settings = dict(full=(0, 0), K0=(length, 0), K1=(length+1, 0),
                        T0=(0, length), T1=(0, length+1), T2=(0, length+2))
        for label, (u, v) in settings.items():
            count = stats.setdefault(label, Counter())
            for signs in product((-1, 1), repeat=3):
                k, b, t, c = trial(d, length, signs, u, v)
                paths = [''.join('+' if x > 0 else '-' for x in p) for p, _ in (k, b, t, c)]
                if label == 'full':
                    lookup[d, length, signs] = paths
                kb, tc = difference(k, b), difference(t, c)
                row = dict(d=d, length=length, condition=label, signs=signs,
                           paths=paths, KB=kb, TC=tc)
                lines.append(json.dumps(row, separators=(',', ':')))
                count['n'] += 1
                for pair, a in [('KB', kb), ('TC', tc)]:
                    changed = a['action'] is not None
                    count[pair] += changed
                    count[pair+'_off_time'] += changed and a['action'] != length + 2
                    count[pair+'_at_or_beyond'] += changed and length >= d
                    count[pair+'_changed_yield'] += changed and a['delta'] != 0
    matched = 0
    for line in ledger.splitlines():
        policy, mode, d, lag, s, h, donor, k, m, b, t, c, x, e = json.loads(line)
        if policy == 'slope' and mode in ('five', 'peak') and lag == 0:
            signs = tuple(1 if p[0] == '+' else -1 for p in (h, k, t))
            require(lookup[d, len(h), signs] == [k, b, t, c], 'cross-check')
            matched += 1
    require(matched == 2048 and len(lines) == 960, 'scope')
    return stats, '\n'.join(lines) + '\n'
