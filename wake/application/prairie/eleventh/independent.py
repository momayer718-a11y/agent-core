"""Second physical implementation. Sets of tray positions and absolute deadlines.
Position n is in transit on the slower span. No survey modules are imported.
"""
from collections import Counter
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent


def require(test, where):
    if not test:
        raise ValueError(where)


def read(*files):
    for name in files:
        with (ROOT/(name+'.jsonl')).open() as f:
            for line in f:
                yield json.loads(line)


def initial(n, k, length=1):
    place = {0: 0, 1: 1, 2: n}[length]
    return frozenset([place, *range(n-k+1, n)]), 0, 0, 0


def assess(n, d, h, state, *, r=None, priority=1, mirror=False, remove=0,
           blocked=False, fixed=False, isolate=False, replay=None):
    trays, a, b, rocker = state
    history, log, seen = [], [], {}
    clock = 0
    ref = 0
    while len(history) < 200_000:
        now = trays, max(0, a-clock), max(0, b-clock), max(0, rocker-clock)
        key = (now, ref)
        if key in seen:
            return history, log, seen[key]
        seen[key] = clock
        history.append(now)
        after = set()
        choice = process = press = refill = 0
        for i in trays:
            if i == n:
                after.add(1)
                continue
            to = (i+1) % n
            if to in trays or (blocked and i == 1):
                after.add(i)
                continue
            if i == 0:
                if n not in trays:
                    if fixed:
                        choice = 3
                    elif clock < a and remove != 1:
                        choice = 1
                    if (r is not None and clock < b and remove != 2
                            and (not choice or priority == 2)):
                        choice = 2
                after.add(0 if not choice else n if choice == 2 else 1)
            else:
                after.add(to)
                if i == 1:
                    process = 1
                if i == d-1:
                    press = 1
                if to == 0:
                    refill = 1
        require(len(after) == len(trays), (n, now))
        trays = frozenset(after)
        if r is None:
            side = (2 if mirror else 1) if press else 0
        else:
            side = (1 if clock < rocker else 2) if press else 0
            if mirror and side:
                side = 3-side
        if isolate:
            side = 0
        if replay is not None:
            pulse = replay[1][ref][2]
            side = 3-pulse if pulse else 0
            press = int(bool(side))
            ref += 1
            if ref == len(replay[1]):
                ref = replay[2]
        log.append((choice, process, side, press, refill))
        clock += 1
        if refill and r is not None:
            rocker = clock+r
        if side == 1:
            a = clock+h
        if side == 2:
            b = clock+h
    raise RuntimeError('unresolved')


def summarize(trial, single=False):
    hist, actions, lag = trial
    period = len(hist)-lag
    path, jobs, sides, strokes, _ = zip(*actions[lag:])
    x, y = path.count(1), path.count(2)
    u = sum(s[1] > 0 for s in hist[lag:])
    v = sum(s[2] > 0 for s in hist[lag:])
    require(x+y+path.count(3) == sum(jobs), (x, y, jobs))
    if not single:
        return [lag, period, sum(jobs), x, y, sides.count(1), sides.count(2), u, v]
    on = ''.join(map(str, strokes))
    gap = max(map(len, (on+on).split('1')))+1 if '1' in on else 0
    return [lag, period, x+y+path.count(3), sum(jobs), sum(strokes), gap, u, v, x, y,
            sum(a[1] for a in actions[:lag]), sum(a[3] for a in actions[:lag])]


def check_first():
    totals = Counter()
    source = read('loop')
    for n in range(8, 25):
        row = next(source)
        require(row['n'] == n, n)
        groups = iter(row['groups'])
        for k in range(2, n//2+1):
            root = initial(n, k)
            for d in range(4, n-k+2):
                i, j, lines = next(groups)
                require((i, j, len(lines)) == (k, d, n), (n, i, j))
                for h, ids in enumerate(lines, 1):
                    def run(s=root, **kw):
                        return assess(n, d, h, s, **kw)
                    actual = run()
                    start = actual[0][actual[2]]
                    tests = (actual, run(initial(n, k, 0)), run(blocked=True),
                             run(isolate=True), run(mirror=True), run(replay=actual),
                             run(fixed=True), run(start, remove=1), run(start, remove=2),
                             run(start, isolate=True), run(start, fixed=True))
                    allrows = [summarize(t, True) for t in tests]
                    require(allrows == [row['catalog'][p] for p in ids], (n,k,d,h))
                    a, idle, late = (allrows[t] for t in (0, 6, 10))
                    require(all(not allrows[i][2] for i in (1, 2, 3, 4, 5, 7, 9)), ids)
                    require(a[6]*allrows[5][1] == a[1]*allrows[5][7], ids)
                    require(a[2]*allrows[8][1] == a[1]*allrows[8][2], ids)
                    live = a[6] == a[1]
                    relieved = idle[6] == idle[1]
                    if live:
                        require(late[6] == late[1] and n*a[2] == k*a[1], ids)
                    totals['open' if live else 'gapped' if a[2] else 'stop'] += 1
                    totals['lost_early'] += live and not relieved
                    totals['gained_early'] += relieved and not live
                    totals['budget_failed'] += k*h >= n and not live
                    totals['budget_dead'] += k*h >= n and not a[2]
                    totals['full_speed'] += n*a[2] == k*a[1]
        require(next(groups, None) is None, n)
    require(next(source, None) is None, 'trailing loop rows')
    require(totals == Counter(open=14061, gapped=8145, stop=946, lost_early=2818,
                              gained_early=54, budget_failed=4207, budget_dead=223,
                              full_speed=19079), totals)
    print('loop', dict(totals), flush=True)


def classify(x):
    if not x[2]:
        return '-'
    if x[3] and x[4]:
        return 'M'
    side = int(bool(x[4]))
    letter = 'AB'[side]
    pure = x[7+side] == x[1] and not x[8-side] and x[5+side] and not x[6-side]
    return letter if pure else letter.lower()


def check_third():
    source = read('rocker_a', 'rocker_b', 'rocker_c')
    totals = Counter()
    for n in range(8, 19):
        row = next(source)
        require(row['n'] == n, n)
        it = iter(row['groups'])
        for k in range(2, n//2+1):
            for d in range(4, n-k+2):
                for h in range(1, n+1):
                    i, j, t, group = next(it)
                    require((i,j,t,len(group)) == (k,d,h,n+1), (n,k,d,h))
                    for r, ids in enumerate(group):
                        def test(s, index, **kw):
                            x = assess(n, d, h, s, r=r, **kw)
                            record = summarize(x)
                            require(record == row['catalog'][index], (n,k,d,h,r,record))
                            return x, classify(record)
                        runs, outcomes = [], ''
                        for z in range(8):
                            x, label = test(initial(n, k, z%2+1), ids[z],
                                            priority=z//2%2+1, mirror=z>=4)
                            runs.append(x)
                            outcomes += label
                        dual = outcomes[:4] == 'ABAB'
                        require(dual == (len(ids) == 10), outcomes)
                        require(dual == (k == n//2 and d == 4 and h >= 4 and r == 2),
                                (n,k,d,h,r))
                        totals['groups'] += 1
                        totals['tie_diff'] += outcomes[:2] != outcomes[2:4]
                        totals['dual'] += dual
                        totals['predicted_subset'] += n == 2*k and d == 4 and r == 2 and h >= 5
                        if not dual:
                            continue
                        require(outcomes[4:] == 'MMMM', outcomes)
                        for z in (0, 1):
                            base = runs[z]
                            s = base[0][0]
                            x = row['catalog'][ids[z]]
                            require(x[2]*(n if z == 0 else 3) == x[1]*(k if z == 0 else 1), x)
                            block, off, swapped, own, spare = ids[8+z]
                            require(test(s, block, blocked=True)[1] == '-', block)
                            require(test(s, off, isolate=True)[1] == '-', off)
                            require(test(s, swapped, replay=base)[1] == 'BA'[z], swapped)
                            phases = base[0][base[2]:]
                            require(len(own) == len(spare) == len(phases), x)
                            for now, a, b in zip(phases, own, spare):
                                require(test(now, a, remove=z+1)[1] == '-', now)
                                require(test(now, b, remove=2-z)[1] == 'AB'[z], now)
                                totals['phases'] += 1
        require(next(it, None) is None, n)
    require(next(source, None) is None, 'trailing rocker rows')
    require(totals == Counter(groups=106636, tie_diff=15463, dual=110,
                              predicted_subset=54, phases=1140), totals)
    print('rocker', dict(totals), flush=True)


if __name__ == '__main__':
    check_first()
    check_third()
