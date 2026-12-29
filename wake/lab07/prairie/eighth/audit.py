"""Independent four-port audit from paths and action strings."""
from collections import Counter
from csv import DictReader
from itertools import product, combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EDGES = ((0, 1), (0, 2), (1, 3), (2, 3), (1, 2))
LABELS = 'LRPQ'


def simple(s, t, edges=EDGES):
    def dfs(vertices, used):
        here = vertices[-1]
        if here == t:
            yield (len(used), vertices, used)
            return
        for i, edge in enumerate(edges):
            if here in edge and (nxt := sum(edge)-here) not in vertices:
                yield from dfs(vertices+(nxt,), used+(i,))
    return [p for _, _, p in sorted(dfs((s,), ()))]


ALPHA, BETA = simple(1, 2), simple(0, 3)
assert ALPHA == [(4,), (0, 1), (2, 3)]
assert BETA == [(0, 2), (1, 3), (0, 4, 3), (1, 4, 2)]


def rows(name):
    with (ROOT/name).open() as f:
        yield from DictReader(f, delimiter='\t')


def bill(h, residual, unit, price=None):
    w = [unit*a+b if a else float('inf') for a, b in zip(h, residual)]
    if price is not None and h[-1]:
        w[-1] = price
    return w


def pick(w, routes):
    costs = [sum(w[i] for i in path) for path in routes]
    best = min(costs)
    assert best < float('inf')
    return costs.index(best), costs.count(best) == 1, costs


def deposit(H, q, h, path):
    z = list(h)
    for i in path:
        assert h[i] > 0
        z[i] += q
    return tuple(min(H, max(0, v-1)) for v in z)


def audit_word(H, q, r, initial, beta, alpha=None, unit=1):
    marker = beta.index('|')
    states = []
    h = initial
    clean = True
    reject = 0
    margins, ties = [], []
    if alpha:
        assert len(alpha) == len(beta) and alpha.index('|') == marker
        alpha = alpha.replace('|', '')
    for j, ch in enumerate(beta.replace('|', '')):
        assert h not in states
        states.append(h)
        w = bill(h, r, unit)
        y, one, costs = pick(w, BETA)
        assert LABELS[y] == ch
        margins.append(min(costs[:2])-min(costs[2:]))
        ties.append(not one)
        clean &= one
        path = BETA[y]
        if alpha:
            a, unique, _ = pick(w, ALPHA)
            assert 'xst'[a] == alpha[j]
            clean &= unique
            if not reject and (a or y > 1):
                reject = j+1
            path += ALPHA[a]
        h = deposit(H, q, h, path)
    assert states[marker] == h
    return states, reject, clean, margins, ties


def fixed_category(H, q, r, initial, k, unit):
    # Brent's doubling algorithm. Count crossings and skips along the final block.
    h = initial
    anchor = None
    span, n, touched = 1, 0, False
    while h != anchor:
        if not h[4]:
            return 'lost' if touched else 'miss', False
        if anchor is None or n == span:
            if anchor is not None:
                span *= 2
            anchor, n, mask = h, 0, 0
        w = bill(h, r, unit, k)
        step, _, _ = pick(w, BETA)
        touched |= step >= 2
        mask |= 1 if step >= 2 else 2
        h = deposit(H, q, h, BETA[step])
        n += 1
    assert mask in (1, 3)
    return ('mixed' if mask == 3 else 'only'), all(h)


def grid():
    cuts = iter(rows('cuts.tsv'))
    tally = Counter()
    base_rows = rows('bases.tsv')
    params = product(range(2, 9), range(1, 6), *([range(5)]*4))
    for idx, (g, par) in enumerate(zip(base_rows, params, strict=True), 1):
        H, q, *s = par
        assert int(g['id']) == idx and tuple(int(g[k]) for k in 'Hqabcd') == par
        r = tuple(s)+(0,)
        pre, reject, clean, _, _ = audit_word(H, q, r, (H,)*5, g['beta'], g['alpha'])
        assert int(g['fail']) == reject
        anchor = g['beta'].index('|')
        phases = [] if reject else pre[anchor:]
        assert len(phases) == int(g['cuts'])
        hits = 0
        for phase, h in enumerate(phases):
            c = next(cuts)
            assert c['id'] == g['id'] and int(c['phase']) == phase
            assert tuple(map(int, c['dawn'])) == h
            post, _, unique, gaps, ties = audit_word(H, q, r, h, c['beta'])
            start = c['beta'].index('|')
            loop = post[start:]
            seq = c['beta'].replace('|', '')
            first = next((i+1 for i, ch in enumerate(seq) if ch in 'PQ'), 0)
            loss = sum(1 for z in post if z[4]) if not post[-1][4] else 0
            assert (int(c['first']), int(c['loss'])) == (first, loss)
            assert int(c['ties']) == sum(ties[start:]) and all(loop[-1][:4]) == int(c['all4'])
            assert fixed_category(H, q, r, h, None, 1)[0] == c['kind']
            tally[c['kind']] += 1
            xs = set(z[4] for z in loop)
            assert (min(xs), max(xs)) == (int(c['lo']), int(c['hi']))
            changes = set()
            for z, delta in zip(loop, gaps[start:]):
                if not z[4] or not delta:
                    continue
                for price in xs:
                    _, _, costs = pick(bill(z, r, 1, price), BETA)
                    new = min(costs[:2]) - min(costs[2:])
                    if new*delta < 0:
                        changes.add('less' if delta > 0 else 'more')
            assert changes == {x for x in ('less', 'more') if c[x] == '1'}
            if not changes:
                assert c['mixed_at'] == c['copy_at'] == '.'
                continue
            hits += 1
            tally['unique'] += clean and unique
            tally['intact'] += int(c['all4'])
            tally['no_tie'] += int(c['ties']) == 0
            tally['opposite'] += (r[0]-r[1])*(r[2]-r[3]) < 0
            tally[''.join(sorted(changes))] += 1
            mixed, copies = [], []
            for k in range(2*(H+4)+1):
                if fixed_category(H, q, r, h, k, 1)[0] == 'mixed':
                    mixed.append(str(k))
                if all((delta > 0) == (delta + z[4] > k)
                       for z, delta in zip(post, gaps)):
                    copies.append(str(k))
            assert '1' in mixed and c['mixed_at'] == ','.join(mixed)
            assert c['copy_at'] == (','.join(copies) or '-')
            tally['copy'] += bool(copies)
        assert hits == int(g['hits'])
        tally['eligible'] += bool(phases)
        tally['some'] += hits > 0
        tally['all'] += hits > 0 and hits == len(phases)
    assert not list(cuts)
    assert tally == Counter(eligible=20151, some=1176, all=366, miss=38226, lost=1532,
                            mixed=2362, less=1456, more=44, lessmore=244, unique=96,
                            intact=1622, no_tie=878, opposite=1574, copy=54)


def audit_examples():
    # Test order classes independently on a finer grid, then replace the
    # representative by a different point in the same face where possible.
    from slants import fractions, cells
    def rank(u, v, m):
        s = [u % m, v % m, -u % m, -v % m, m//2, 0]
        return tuple((a < b)-(a > b) for a, b in combinations(s, 2))
    reps = {rank(i, j, 6): d for i, j, d in fractions()}
    assert len(reps) == 24
    for m in (8, 10, 18, 40):
        assert {rank(x, y, m) for x, y in product(range(m), repeat=2)} == set(reps)
    # Bound each difference by the initial conditions and the straight-path strip.
    tallies = Counter()
    for H in range(2, 13):
        for u, v, dim in cells(H):
            assert abs(u-v) <= 12*(H-1) and min(u, v) <= 6*H and max(u, v) >= -6*H
            assert reps[rank(u, v, 6)] == dim
            tallies[H, dim] += 1
    assert sum(n*H for (H, dim), n in tallies.items()) == 1529077
    for r in rows('cells.tsv'):
        assert int(r['cells']) == tallies[int(r['H']), int(r['dim'])]
    checked = set()
    for e in rows('examples.tsv'):
        H, q, u, v, phase = (int(e[k]) for k in ('H', 'q', 'u6', 'v6', 'phase'))
        start = tuple(map(int, e['start'].split(',')))
        key = H, q, u, v, phase
        if key in checked:
            continue
        checked.add(key)
        for unit, shift in [(6, range(6)), (8, [0, 1, 3, 4, 5, 7])]:
            a, b = (unit*(z//6)+shift[z % 6] for z in (u, v))
            assert rank(u, v, 6) == rank(a, b, unit)
            r = tuple(unit*H + max(0, x) for x in (-a, a, b, -b))+(0,)
            h = (H,)*5
            pre, clean = [], True
            while h not in pre:
                pre.append(h)
                w = bill(h, r, unit)
                i, unique, _ = pick(w, ALPHA)
                j, one, _ = pick(w, BETA)
                assert i == 0 and j < 2 and unique
                clean &= one
                h = deposit(H, q, h, ALPHA[i]+BETA[j])
            assert pre[pre.index(h)+phase] == start
            post, _, unique, gaps, _ = audit_word(H, q, r, start, e['beta'], unit=unit)
            assert int(e['clean']) == (unique and clean)
            assert int(e['intact']) == all(post[-1])
            start_index = e['beta'].index('|')
            low, high = 0, float('inf')
            for z, delta in list(zip(post, gaps))[start_index:]:
                if delta > 0:
                    high = min(high, delta + unit*z[4])
                else:
                    low = max(low, delta + unit*z[4])
            if unit == 6:
                assert (low, high) == (int(e['lo6']), int(e['hi6']))
            else:
                assert (low < high) == (int(e['lo6']) < int(e['hi6']))
            if unit == 6:
                # Direct trial at every possible breakpoint. For a price above
                # this set every surviving straight option dominates any crossing.
                fees = {0, unit}
                for diff in (u, v, -u, -v):
                    fees.update(diff+6*j for j in range(1-H, H) if diff+6*j >= 0)
                bands = []
                for part in e['prices'].split(','):
                    if part != '-':
                        first, last = part.rstrip('f').split('-')
                        bands.append((int(first), int(last), part.endswith('f')))
                for k in fees:
                    cat, full = fixed_category(H, q, r, start, k, unit)
                    found = [f for p, t, f in bands if p <= k < t]
                    assert found == ([full] if cat == 'mixed' else [])
    return len(checked)


def delay_check():
    from slants import before, run, intervals
    from delay import bands
    count = Counter()
    for e in rows('delay.tsv'):
        H, q, u, v, phase = (int(e[k]) for k in ('H','q','u6','v6','phase'))
        initial = tuple(map(int, e['start'].split(',')))
        pre, unique = before(H, q, u, v)
        assert pre[phase] == initial
        kind, traj, loop, _ = run(H, q, u, v, initial)
        assert kind == 'mixed' and len(loop) == len(e['beta'].split('|')[1])
        assert e['beta'].replace('|','') == ''.join(z[1] for z in traj)
        assert (unique and not any(z[3] for z in traj)) == int(e['clean'])
        assert e['beta'].index('|') == e['possible'].index('|')
        allowed = e['possible'].replace('|','')
        for (h, _, _, _), letter in zip(traj, allowed, strict=True):
            ctrl = list(intervals(H, q, u, v, h))
            direct = list(bands(H, q, u, v, h))
            labels = [('F' if ok else 'M') if w == 'mixed' else
                      ('O' if w == 'only' else 'X') for i, j, w, ok in ctrl]
            assert [(i,j,k) for (i,j,_,_),k in zip(ctrl, labels)] == direct
            assert letter == min(labels)
            count['days'] += 1
        assert allowed[0] == 'X'
        # Count the re-entry loss across the cycle seam as well.
        tail = e['possible'].split('|')[1]
        ext = allowed + tail[0]
        assert int(e['reversal']) == int('FX' in ext or 'MX' in ext)
        first = next((i for i, x in enumerate(allowed) if x in 'FM'), -1)
        assert first == int(e['first'])
        count['reverse'] += int(e['reversal'])
        count['loop'] += len(loop)
        assert not int(e['pair'])
        assert not ({z[:4] for z,r,d,t in loop if r in 'PQ'} &
                    {z[:4] for z,r,d,t in loop if r in 'LR' and d < 6*z[4]})
        if e['broken'] == '-1':
            assert all(all(z[0]) for z in loop)
            assert not int(e['exact']) and e['common_alive'] == '-'
            assert q == H and min(z[0][4] for z in loop) == 1
            assert min(min(z[0][:4]) for z in loop) == 1
            if set(tail) == {'X'}:
                assert set(allowed) == {'X'}
                count['hard'] += 1
                count['strict'] += int(e['clean'])
                count['open'] += int(e['dim'] == '2')
            else:
                assert set(tail) == {'F', 'X'}
                count['split'] += 1
        else:
            count['three'] += 1
            assert int(e['exact']) and e['common_mix'] != '-'
            assert set(tail) == {'M'} and loop[0][0].count(0) == 1
            broken = next(i for i, z in enumerate(traj) if not all(z[0]))
            assert broken == int(e['broken'])
            count['early'] += first < broken
            count['same'] += first == broken
            check_three(H, q, u, v, loop)
    assert count == Counter(days=30226, loop=11622, reverse=300, hard=76, strict=64,
                            open=24, split=76, three=1044, early=1040, same=4)


def check_three(H, q, u, v, loop):
    # Find the single straight passage and the single crossing geometrically.
    z = loop[0][0]
    straight, = [p for p in BETA[:2] if all(z[i] for i in p)]
    cross, = [p for p in BETA[2:] if all(z[i] for i in p)]
    i, = set(straight)-set(cross)
    j, = set(cross)-set(straight)-{4}
    offsets = (0,u,v,0,0)
    delta = offsets[j]-offsets[i]
    if z[j] == z[4]:
        price = max(0, -delta)
    else:
        charges = {D for _, ch, D, _ in loop if ch in 'PQ'}
        assert len(charges) == 1
        price = charges.pop()-6
    for h, ch, D, _ in loop:
        assert D == 6*(h[i]-h[j])-delta
        cat, _ = fixed_category(H, q, offsets, h, price, 6)
        assert cat == 'mixed'


def sensor_check():
    cases = {i: e for i, e in enumerate(rows('delay.tsv'), 1) if e['first'] == '-1'}
    assert len(cases) == 76
    nphases = 0
    out = iter(rows('sensors.tsv'))
    for i, e in cases.items():
        H, q, u, v = (int(e[k]) for k in ('H','q','u6','v6'))
        h = tuple(map(int, e['start'].split(',')))
        r = (0,u,v,0,0)
        trajectory = audit_word(H, q, r, h, e['beta'], unit=6)[0]
        loop = trajectory[e['beta'].index('|'):]
        for phase, dawn in enumerate(loop):
            entry = next(out)
            nphases += 1
            assert entry['same'] == entry['bit5'] == '1'
            assert entry['lag5'] == '0' and entry['lag'].endswith('!')
            word = e['beta'].split('|')[1]
            rotated = word[phase:]+word[:phase]
            nth = next(i for i,x in enumerate(rotated) if x in 'PQ')
            assert entry['lag'][:nth] == rotated[:nth] and len(entry['lag']) == nth+2
            assert entry['lag'][-2] in 'LR'
            assert (int(entry['case']), int(entry['phase'])) == (i, phase)
            for mode in ('lag', 'bit'):
                seq = entry[mode]
                now = dawn if mode == 'lag' else h
                prev = loop[phase-1][4] if mode == 'lag' else None
                seen = set()
                for letter in seq:
                    if letter == '|':
                        anchor = (now, prev)
                    elif letter == '!':
                        assert not now[4]
                    else:
                        assert now[4] and (now, prev) not in seen
                        seen.add((now, prev))
                        price = prev if mode == 'lag' else (1 if now[4] == 1 else H)
                        j, _, _ = pick(bill(now, r, 6, 6*price), BETA)
                        assert letter == LABELS[j]
                        prev = now[4] if mode == 'lag' else None
                        now = deposit(H, q, now, BETA[j])
                assert int(entry[mode+'5']) == all(now)
                if '|' in seq:
                    assert (now, prev) == anchor
                else:
                    assert seq.endswith('!')
                if mode == 'bit':
                    assert (seq == e['beta']) == int(entry['same'])
    assert nphases == 844 and not list(out)


def clockworld(e):
    H, q, u, v = (int(e[k]) for k in ('H','q','u6','v6'))
    initial = tuple(map(int, e['start'].split(',')))
    trajectory = audit_word(H, q, (0,u,v,0,0), initial, e['beta'], unit=6)[0]
    return H, q, (0,u,v,0,0), trajectory[e['beta'].index('|'):]


def play_prices(block, H, q, r, enc, five):
    def play(block, fees):
        for k in fees:
            after = set()
            for h in block:
                j, _, _ = pick(bill(h, r, 6, k), BETA)
                nxt = deposit(H, q, h, BETA[j])
                assert nxt[4] and (not five or all(nxt))
                after.add(nxt)
            block = after
        return block
    head, cycle = ([int(k) for k in p.split(',') if k] for p in enc.split('|'))
    assert cycle and min(head+cycle) >= 0
    block = play(set(block), head)
    assert play(block, cycle) == block


def horizon(H, q, r, loop, full):
    """No DFS. Advance the entire set of price prefixes, merging equal images."""
    machine = {}
    blocks = {frozenset(loop)}
    counts = []
    while blocks:
        assert len(counts) < 100
        counts.append(len(blocks))
        reachable = set()
        for block in blocks:
            for z in block:
                if z in machine:
                    continue
                fees = bill(z, r, 6, 0)
                _, _, costs = pick(fees, BETA)
                gap = min(costs[:2])-min(costs[2:])
                def out(routes):
                    value = [sum(fees[i] for i in route) for route in routes]
                    if min(value) == float('inf'):
                        return None
                    nxt = deposit(H, q, z, routes[value.index(min(value))])
                    return nxt if nxt[4] and (not full or all(nxt)) else None
                machine[z] = (gap, out(BETA[:2]), out(BETA[2:]))
            order = [machine[z] for z in block]
            for p in {0} | {d for d,l,x in order if 0 < d < float('inf')}:
                new = frozenset(x if p < d else l for d,l,x in order)
                if None not in new:
                    reachable.add(new)
        blocks = reachable
    return counts


def proof4():
    source = list(rows('delay.tsv'))
    worlds = {}
    counts = Counter()
    for s in rows('schedules.tsv'):
        i = int(s['case'])
        if i not in worlds:
            worlds[i] = clockworld(source[i-1])
        H, q, r, loop = worlds[i]
        full = s['target'] == 'five'
        joint = s['phases'] == '*'
        block = loop if joint else [loop[int(p)] for p in s['phases'].split(',')]
        counts[full, joint, s['feasible']] += 1
        if s['feasible'] == 'yes':
            play_prices(block, H, q, r, s['prices6'], full)
        elif s['feasible'] == 'no':
            ns = horizon(H, q, r, block, full)
            assert len(ns) == int(s['safe'])+1
            if i == 47 and not full:
                assert ns == [1,2,4,8,16,36,80,232,815,2135,4170,8666,11027,4082,
                              2735,2098,2558,2327,4883,4472]
        else:
            assert s['feasible'] == 'cut' and s['prices6'] == '?'
    assert len(worlds) == 76
    for full in [False, True]:
        assert [counts[full, True, outcome] for outcome in ('yes','no','cut')] == [20,8,48]
        assert [counts[full, False, outcome] for outcome in ('yes','no','cut')] == [1248,0,3080]
    totals = list(rows('search.tsv'))
    assert len(totals) == 152 and sum(int(r['expanded']) for r in totals) == 34585798
    assert all(int(r['expanded']) <= 300000 for r in totals)


def certify(H, q, r, loop, one, groups):
    """Check the inequalities of a failure proof with direct path prices."""
    for table in (one, groups):
        for group, rank in table.items():
            assert rank >= 1
            pts = {0}
            for z in group:
                fees = bill(z, r, 6, 0)
                _, _, cost = pick(fees, BETA)
                value = min(cost[:2])-min(cost[2:])
                if 0 < value < float('inf'):
                    pts.add(value)
            for price in pts:
                new = set()
                for h in group:
                    which = pick(bill(h, r, 6, price), BETA)[0]
                    new.add(deposit(H, q, h, BETA[which]))
                if all(h[4] for h in new):
                    # Check that this price forces either one doomed start
                    # or a whole doomed group of smaller rank.
                    assert any(one.get((h,), rank) < rank for h in new) or (
                        table is groups and groups.get(tuple(sorted(new)), rank) < rank)
    return groups[tuple(sorted(loop))]


def proof5():
    worlds = {n: clockworld(e) for n, e in enumerate(rows('delay.tsv'), 1) if e['first']=='-1'}
    labels = {i: ({}, {}) for i in worlds}
    raw = list(rows('exclusions.tsv'))
    assert len(raw) == 3146
    for z in raw:
        group = tuple(tuple(int(c, 16) for c in h) for h in z['states'].split(','))
        i = int(z['case'])
        assert all(len(h) == 5 and max(h) <= worlds[i][0] and h[4] for h in group)
        db = labels[i][int(z['type'] == 'joint')]
        assert group not in db
        db[group] = int(z['rank'])
    old = {(int(z['case']), z['target'], z['phases']):z['feasible'] for z in rows('schedules.tsv')}
    wanted = set()
    for i, (H, q, r, loop) in worlds.items():
        for what in ('x', 'five'):
            wanted.add((i, what, '*'))
            wanted.update((i, what, f'{a},{b}') for a,b in combinations(range(len(loop)), 2))
    assert len(old) == 8808 and set(old) == wanted
    meta = list(rows('delay.tsv'))
    results = {}
    cases = {int(z['case']):z for z in rows('complete.tsv')}
    assert cases.keys() == worlds.keys()
    lower = {int(z['case']):z for z in rows('prefixes.tsv')}
    totals = Counter()
    for i, e in cases.items():
        H, q, r, loop = worlds[i]
        assert e['prior'] == old[i, 'five', '*'] == old[i, 'x', '*']
        assert e['prior'] in ('cut', e['final'])
        totals[e['final']] += 1
        if e['final'] == 'yes':
            play_prices(loop, H, q, r, e['prices6'], True)
        else:
            assert e['final'] == 'no'
            bound = certify(H, q, r, loop, *labels[i])
            low = lower[i]
            prices = list(map(int, low['prices6'].split(',')))
            assert min(prices) >= 0 and len(prices) == int(low['safe']) == bound-1
            for h in loop:
                for k in prices:
                    j = pick(bill(h, r, 6, k), BETA)[0]
                    h = deposit(H, q, h, BETA[j])
                    assert all(h)
            totals[bound] += 1
        results[i] = e['final']
    assert sum(meta[i-1]['clean'] == '1' for i in results if results[i]=='no') == 24
    assert all(meta[i-1]['dim'] != '2' for i in results if results[i]=='no')
    assert totals == Counter(yes=48, no=28) + Counter({17:14,18:8,20:6})
    censored = {t for t in old if old[t] == 'cut'}
    for e in rows('resolved.tsv'):
        i, p = int(e['case']), e['phases']
        H, q, r, loop = worlds[i]
        for target in ('x','five'):
            censored.remove((i, target, p))
        assert e['both'] == (results[i] if p == '*' else 'yes')
        if e['both'] == 'yes':
            block = loop if p == '*' else [loop[int(j)] for j in p.split(',')]
            play_prices(block, H, q, r, e['prices6'], True)
    assert not censored


def neighborhood():
    # Exact units of 1/600; z = z100/100. Test near both ends and both sides.
    for z100 in (-99, -50, -1, 0, 1, 50, 99, 100):
        r = (0, -3800+z100, 2000, 0, 0)
        initial = (6,9,6,9,9)
        post, _, clean, gaps, _ = audit_word(9, 9, r, initial, 'RRL|RRRRRQRRL', unit=600)
        assert clean
        ring = post[3:]
        margins = [n+600*h[4] for n,h in zip(gaps[3:], ring)]
        assert margins == [-2600,-1400,-800,-200,400,800-z100,-200+z100,400+z100,800]
        if z100 < 0:
            for p in range(9):
                h = ring[p]
                for j in range(9):
                    a = pick(bill(h, r, 600, 800), BETA)[0]
                    h = deposit(9, 9, h, BETA[a])
                    assert h == ring[(p+j+1) % 9]
        if z100 > 0:
            fees = [0,400,0,400,400+z100,400,1000,0]
            cycle = [0,0,400,0,0,0,0,0,0,0,0,400,0,0,400,0]
            block = set(ring)
            for n, price in enumerate(fees+cycle):
                if n == len(fees):
                    anchor = block
                after = set()
                for h in block:
                    j = pick(bill(h, r, 600, price), BETA)[0]
                    after.add(deposit(9, 9, h, BETA[j]))
                block = after
                assert all(all(h) for h in block)
            assert block == anchor
