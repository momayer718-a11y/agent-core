"""After a single crossing on a temporary span, both spans remain unused.
Times in the backbone record are absolute until the cycle, then relative.
"""
import json
from collections import Counter
from rocker import launch, run, classify
from loop import moves, shift, max_gap, queue


def distance(t, bits):
    # The contact at t affects the next tick, never t itself.
    for a in range(1, len(bits)+1):
        if bits[(t-a) % len(bits)]:
            return a
    raise ValueError('empty cycle')


def conveyor(n, k, d, repair, board, blocked=False):
    if board:
        x, pending, *_ = launch(n, k, board)
    else:
        x, pending, _ = queue(n, k)
    seen = {}
    cells, acts = [], []
    t = 1
    while t <= 200_000:
        if t >= repair:
            if x in seen:
                break
            seen[x] = t
        cells.append(x)
        # Before repair there is no powered opportunity: the earliest press
        # is at d-1, effective at d. The fixed track wins even if repair == d.
        g = moves(n, x, t >= repair, blocked)
        x = shift(n, x, g)
        if pending:
            x |= 2
            pending = 0
        acts.append(g)
        t += 1
    else:
        raise RuntimeError('unresolved')
    first = seen[x]
    before = acts[:first-1]
    tail = acts[first-1:]
    if blocked:
        if any(x & (2 | (1 << (d-1))) for x in acts):
            raise ValueError('blocked processor')
        return None
    if any(x & 1 for x in acts[:repair-1]):
        raise ValueError('reused')
    deliveries = [j for j, x in enumerate(acts[:repair-1], 1) if x & 2]
    if deliveries != ([board] if board else []):
        raise ValueError('seed transfer')
    inlets = [(g >> (n-1)) & 1 for g in tail]
    roller = [(g >> (d-1)) & 1 for g in tail]
    launch_bits = [g & 1 for g in tail]
    if not (sum(inlets) == sum(roller) == sum(launch_bits)
            and sum(roller)*n == k*len(tail)):
        raise ValueError('steady rate')
    lags = [distance(t, inlets) for t, p in enumerate(roller) if p]
    code = [first, len(tail), cells[first-1], deliveries,
            [j for j, g in enumerate(before, 1) if g & 1],
            [j for j, g in enumerate(launch_bits) if g],
            [j for j, g in enumerate(inlets) if g],
            [j for j, g in enumerate(roller) if g], lags]
    return code, cells[first-1:], inlets, roller


def threshold(info):
    lags = info[0][-1]
    return min(lags), max(lags), max_gap(info[3])


def label(test, r, h):
    small, large, gap = test
    if small <= r < large:
        return 'M'
    board = 'A' if large <= r else 'B'
    return board if h >= gap else board.lower()


def outage(n,k,d,h,r,repair,board,info,holding):
    code, cells, inlets, rolls = info
    conveyor(n,k,d,repair,board,blocked=True)
    states = []
    for t, x in enumerate(cells):
        left = max(0, r+1-distance(t, inlets))
        span = max(0, h+1-distance(t, rolls))
        if span == 0 or (rolls[t] and (1 if left else 2) != holding):
            raise ValueError('unexpected support')
        states.append((x, 0, span if holding == 1 else 0, span if holding == 2 else 0, left))
    rows = []
    # Check both a real coupling and its removal or mirror on this same motion.
    for t, s in enumerate(states):
        x, _, a, b, arm = s
        next_x, _, u, v, angle = states[(t+1) % len(states)]
        if (h if rolls[t] and arm else max(0, a-1)) != u:
            raise ValueError('A charge')
        if (h if rolls[t] and not arm else max(0, b-1)) != v:
            raise ValueError('B charge')
        if (r if inlets[t] else max(0, arm-1)) != angle:
            raise ValueError('rocker')
        if shift(n, x, moves(n, x, True)) != next_x:
            raise ValueError('transport')
        outcomes = []
        for remove in (0, holding, 3-holding):
            trial = run(n,d,h,r,s,exclude=remove)
            if trial is None:
                outcomes.append(None)
                continue
            first = next(([i, z[0]] for i, z in enumerate(trial.log) if z[0]), [-1,0])
            outcomes.append(first+list(trial.describe()))
        rows.append(outcomes)
    # Repeated physical strokes do not depend on lever orientation while idle.
    for mode in ('normal', 'mirror', 'off'):
        a = b = 0
        for t in range(-h, len(states)):
            i = t % len(states)
            _, _, u, v, angle = states[i]
            if t >= 0:
                expected = {'normal': (u,v), 'mirror': (v,u), 'off': (0,0)}[mode]
                if (a,b) != expected:
                    raise ValueError('idle input controls')
            press = rolls[i] and mode != 'off'
            toward_a = bool(angle) != (mode == 'mirror')
            a = h if press and toward_a else max(0, a-1)
            b = h if press and not toward_a else max(0, b-1)
    return rows


def survey():
    for n in range(8,21):
        groups, counter, tests = [], Counter(), []
        for k in range(2, n//2+1):
            for d in range(4, n-k+2):
                for T in range(3,d+1):
                    info = [conveyor(n,k,d,T,b) for b in (1,2,0)]
                    bounds = [threshold(x) for x in info]
                    groups.append([k,d,T,[x[0] for x in info]])
                    for h in range(1,n+1):
                        for r in range(n+1):
                            word = ''.join(label(x,r,h) for x in bounds)
                            counter[word] += 1
                            if word[:2] in ('AB','BA'):
                                result = [outage(n,k,d,h,r,T,j+1,info[j], 'AB'.index(word[j])+1)
                                          for j in (0,1)]
                                tests.append([k,d,h,r,T,word,result])
        yield dict(n=n, groups=groups, counts=dict(sorted(counter.items())),
                   tests=sorted(tests, key=lambda v: v[:5]))


if __name__ == '__main__':
    for row in survey():
        print(json.dumps(row, separators=(',', ':')), flush=True)
