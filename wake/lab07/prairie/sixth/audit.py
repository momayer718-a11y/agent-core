"""Independent replay. No generator imports. Directions encoded as integers."""
from itertools import combinations, product
from random import Random
from functools import lru_cache
from collections import Counter, defaultdict
from pathlib import Path
from json import loads


def read(name):
    return list(map(loads, Path(name+'.jsonl').read_bytes().splitlines()))


def action(s, w, code, grind=False, spray=True, up=False):
    if code is None:
        return []
    lane, bit = divmod(int(code), 2)
    if grind:
        choices = [p for p in s if p//w == lane]
        if not choices:
            return []
        return [(max if bit else min)(choices)]
    choices = [p for p in s if p%w == lane]
    if not choices:
        return []
    p = (max if up else min)(choices)
    side = [q for q in s if q//w == p//w and q != p and (q > p) == bit]
    return [p, min(side, key=lambda q: abs(q-p))] if side and spray else [p]


def step(s, w, k, grind=False):
    return s.difference(action(s, w, k, grind))


def observe(s, w, g):
    return solve(s, w, tuple(i for i in g if i in s and i+w in s))


# Dirichlet solution by local node elimination modulo M. A positive
# determinant <= 4**30 and the bounded potentials give exact zero tests.
M = (1 << 89)-1


@lru_cache(24000)
def solve(s, w, links):
    boundary = [p for p in s if not p % w]
    nbr = {p: [] for p in s}
    for p in s:
        if p%w and p-1 in s:
            nbr[p].append(p-1)
            nbr[p-1].append(p)
    for p in links:
        nbr[p].append(p+w)
        nbr[p+w].append(p)
    seen = set(boundary)
    stack = boundary.copy()
    while stack:
        for q in nbr[stack.pop()]:
            if q not in seen:
                seen.add(q)
                stack.append(q)
    if not any(p%w == w-1 for p in seen):
        return False, set(), set()
    if not links:
        return True, set(), set()
    degree = {p: len(nbr[p]) + int(p%w in (0, w-1)) for p in seen}
    src = {p: int(p%w == 0) for p in seen}
    weights = {p: dict.fromkeys(nbr[p], 1) for p in seen}
    stack = []
    for p in sorted(seen, reverse=True):
        inv = pow(degree[p], -1, M)
        props = {q: t*inv % M for q, t in weights[p].items()}
        stack.append((p, src[p]*inv % M, props))
        for q, f in props.items():
            weights[q].pop(p)
            src[q] = (src[q] + f*src[p]) % M
            for r, z in weights[p].items():
                if r == q:
                    degree[q] = (degree[q]-f*z) % M
                else:
                    weights[q][r] = (weights[q].get(r, 0)+f*z) % M
    val = {}
    for p, source, props in reversed(stack):
        val[p] = (source + sum(t*val[q] for q, t in props.items())) % M
    total = sum(1-val[p] for p in boundary) % M
    assert total
    flow, sole = set(), set()
    for p in links:
        d = (val.get(p, 0)-val.get(p+w, 0)) % M
        if d:
            flow.add(p)
            if d in (total, M-total):
                sole.add(p)
    return True, flow, sole


def timeline(w, h, g, events, spray=True, up=False):
    s = frozenset(range(w*h))
    tracks = []
    old = set()
    for k, grind in events:
        hits = action(s, w, k, grind, spray, up)
        s = s.difference(hits)
        on, flow, sole = observe(s, w, g)
        assert sole <= old
        tracks.append((hits, s, on, flow, sole))
        old = flow
    return tracks


def scores(tracks, w, g):
    def first(pred):
        return next((t for t, row in enumerate(tracks, 1) if pred(row)), 0)
    return [first(lambda r: not r[2]),
            [[first(lambda r: p not in r[1] or p+w not in r[1]),
              first(lambda r: p in r[3]), first(lambda r: p in r[4])] for p in g]]


def sample(name, w, h, wet, first, size, ticks, upward):
    records = read(name)
    assert len(records) == size
    for number, rec in enumerate(records, first):
        rng = Random(number)
        ids = list(range(w*h))
        rng.shuffle(ids)
        contacts = {}
        for t, v in enumerate(ids[:wet], 1):
            for q in (v+w, v-w):
                if q in ids[:t-1]:
                    contacts[min(q, v)] = t
        assert rec[:2] == [number, [[k, contacts[k]] for k in sorted(contacts)]]
        g = tuple(sorted(contacts))
        events = []
        for i in range(ticks):
            grind = not i%3
            k = 2*rng.randrange(h if grind else w) + rng.randrange(2)
            events.append((k, grind))
        for j in range(4):
            acts = [(None if grind and j%2 else k, grind) for k, grind in events]
            track = timeline(w, h, g, acts, j < 2, upward)
            assert scores(track, w, g) == rec[2+j], (number, j)
            if j%2:
                assert all(not r[4] for r in track)
            if j == 2:
                grounded = track
            if j == 3:
                assert all(a[1] <= b[1] for a, b in zip(grounded, track))


def recount(name, ticks):
    rows = read(name)
    stats = read(name+'_counts')
    for k in range(4):
        counts, sheets, firsts = Counter(), Counter(), {}
        count2, sheets2, fst2 = Counter(), Counter(), {}
        on, wins = [0]*ticks, [0]*ticks
        for rec in rows:
            t, times = rec[k+2]
            t2, other = rec[(k^1)+2]
            for i in range(1, (t or ticks+1)):
                on[i-1] += 1
                wins[i-1] += int(0 < t2 <= i)
            hit, extra = set(), set()
            for (p, _), (d, i, u), (e, j, v) in zip(rec[1], times, other, strict=True):
                assert not u or 0 < i < u
                a, b = d or ticks+1, e or ticks+1
                flags = dict(born=True, lost=d, current=i, needed=u, first_needed=i and i==u,
                             kept=u>=b, idle=u>b and i==u, both_idle=u>b and i==u and not j,
                             alive_never_needed=0<u<b and not v, longer=a>b, shorter=a<b)
                for key, keep in flags.items():
                    if keep:
                        hit.add(key)
                        counts[key] += 1
                        firsts.setdefault(key, [rec[0], p])
                if b < a:
                    flags2 = dict(on_at_loss=not t or t>b, still_idle=not i or i>b,
                                  later_current=i>b, then_needed=i>b and u,
                                  both_then_needed=i>b and u and not j)
                    for key, keep in flags2.items():
                        if keep:
                            extra.add(key)
                            count2[key] += 1
                            fst2.setdefault(key, [rec[0], p])
            sheets.update(hit)
            sheets2.update(extra)
        assert stats[k] == dict(total=len(rows), on=on, alone=wins, counts=counts,
                                sheets=sheets, first=firsts)
        assert read('second_counts')[k+(4 if name=='first' else 8)] == [count2, sheets2, fst2]


def audit_samples():
    sample('first', 5, 4, 11, 61000, 2048, 12, False)
    sample('second', 6, 5, 14, 71000, 4096, 15, True)
    recount('first', 12)
    recount('second', 15)


def breadth(w, h, x):
    s = frozenset(range(w*h))
    start = (s-{0}, s)
    seen = {start}
    layer = {'': start}
    depth = []
    rows = [set(range(i*w, i*w+w)) for i in range(h)]
    low = rows[-1] | rows[-2]
    target = {(h-2)*w+x, (h-1)*w+x}
    while layer:
        nxt = {}
        d = [0, 0, 0]
        depth.append(d)
        for word, (a, b) in layer.items():
            for k in range(w*2):
                d[0] += 1
                u = step(a, w, k)
                if not low <= u:
                    continue
                d[1] += 1
                z = step(b, w, k)
                if (u, z) in seen:
                    continue
                d[2] += 1
                seen.add((u, z))
                code = word+str(k)
                if not target <= z and not any(row <= u for row in rows[:-2]):
                    return 'found', code, depth
                nxt[code] = (u, z)
        layer = nxt
    return 'no', None, depth


def audit_search():
    results, tests = read('search'), iter(read('probes'))
    assert [r[:3] for r in results] == [[w, h, x] for w in (3, 4) for h in range(3, 7)
                                         for x in range(1, w-1)]
    for w, h, x, state, code, examined, depth, seen in results:
        assert (state, code, depth) == breadth(w, h, x)
        assert examined == sum(r[0] for r in depth) and seen == 1+sum(r[2] for r in depth)
        if not code:
            continue
        rec = next(tests)
        assert rec[:4] == [w, h, x, code]
        p = w*(h-2)+x
        g = (p,)
        rain = [(k, False) for k in code]
        last = [(2*h-4, True), (2*h-1, True)]
        def run(events, spray=True):
            return timeline(w, h, g, events+last, spray)
        for j, k in enumerate([0, None]):
            events = [(k, True)]+rain
            seq = run(events)
            assert scores(run(events, False), w, g) == rec[5][j]
            end = seq[-1][1]
            assert step(step(seq[-3][1], w, *last[1]), w, *last[0]) == end
            flags = [observe(s, w, edges)[0] for s in [end, end | {p, p+w}] for edges in [g, ()]]
            assert rec[4][j] == [scores(seq, w, g), [r[0] for r in seq], flags]
        s = frozenset(range(1, w*h))
        replay = []
        for i, k in enumerate(code, 1):
            hits = action(s, w, k, spray=False)
            hits += [v for v in seq[i][0][1:] if v in s and v not in hits]
            s = s.difference(hits)
            replay.append(hits)
        assert rec[6] == [replay, {p, p+w} <= s]
        assert rec[7] == [scores(run(rain[:i]+[(0, True)]+rain[i:]), w, g)
                          for i in range(len(code)+1)]
    assert next(tests, None) is None


def audit_cadence():
    recs = read('cadence')
    assert [r[:2] for r in recs] == [[w, m] for w in range(3, 6) for m in ('skip','none')]
    for w, mode, edges, layers, examples in recs:
        p = 2*w+w//2
        g = (p,)
        s = frozenset(range(w*4))
        states = {(s, s): (1, '')}
        checked, denom, total = 0, 1, [0]*3
        initial = [None]*3
        assert len(layers) == 12
        for t, layer in enumerate(layers, 1):
            side = t%3 == 1
            choices = 8 if side else 2*w
            denom *= choices
            delta = [0]*3
            nxt = {}
            for (a, b), (n, prefix) in states.items():
                for k in range(choices):
                    checked += 1
                    u = step(a, w, k, side)
                    z = b if side and (mode=='none' or t==1) else step(b, w, k, side)
                    # Require either direction of a simple path via p.
                    # Test by joining individual legs across two half rows.
                    if not {p, p+w} <= u:
                        continue
                    top = u.intersection(range(2*w, 3*w))
                    bot = u.intersection(range(3*w, 4*w))
                    left, right = set(range(2*w, p+1)), set(range(p, 3*w))
                    if not ((left <= top and {q+w for q in right} <= bot) or
                            (right <= top and {q+w for q in left} <= bot)):
                        continue
                    _, flow, sole = observe(u, w, g)
                    if {p, p+w} <= b and (flow or observe(z, w, g)[1]):
                        continue
                    word = prefix+str(k)
                    if sole:
                        assert not {p, p+w} <= z
                        off = not observe(z, w, g)[0]
                        fix = p in observe(z | {p, p+w}, w, g)[2]
                        for j, ok in enumerate((True, off, off and fix)):
                            if ok:
                                delta[j] += n
                                initial[j] = min(initial[j] or word, word) if not initial[j] or len(initial[j])==t else initial[j]
                    else:
                        old, best = nxt.get((u, z), (0, word))
                        nxt[u, z] = old+n, min(best, word)
            total = [i*choices+j for i,j in zip(total, delta)]
            assert layer == [len(states), len(nxt), delta, total, denom], (w, mode, t)
            states = nxt
        assert checked == edges
        for code, example in zip(initial, examples, strict=True):
            if not code:
                assert example is None
                continue
            assert code == example[0]
            for idx, m in enumerate(['all', mode], 1):
                events = [(None if i%3==0 and (m=='none' or not i and m=='skip') else k,
                           i%3==0) for i,k in enumerate(code)]
                assert scores(timeline(w, 4, g, events), w, g) == example[idx]


def audit_layouts():
    rows = read('layouts')
    assert [r[:2] for r in rows] == [[3, '1534'], [4, '1364']]
    for w, word, ngraphs, losses, pairs, contacts, examples in rows:
        grouped = defaultdict(list)
        for wet in combinations(range(4*w), 2*w):
            grouped[tuple(sorted(set(wet) & {v-w for v in wet}))].append(wet)
        assert len(grouped) == ngraphs
        a, b = Counter(), Counter()
        first = {}
        for g, wet in grouped.items():
            pre = [[(initial, True)] + [(k, False) for k in word] for initial in [0, None]]
            prefix = [timeline(w, 4, g, seq) for seq in pre]
            assert [4*w-len(q[-1][1]) for q in prefix] == losses
            for i, j in product(range(8), repeat=2):
                paths = []
                for path in prefix:
                    track = path.copy()
                    for k in (i, j):
                        s = step(track[-1][1], w, k, True)
                        on, flow, sole = observe(s, w, g)
                        assert sole <= track[-1][3]
                        track.append((None, s, on, flow, sole))
                    paths.append(track)
                z = paths[1][-1][1]
                marked = {'total'}
                for v in g:
                    alive = lambda s: v in s and v+w in s
                    labels = ['born']
                    if len(g)>1:
                        labels.append('multiple')
                    if alive(paths[0][4][1]) and not alive(paths[1][4][1]):
                        labels.append('longer_at_five')
                        if all(v not in r[3] for r in paths[0][:5]):
                            labels.append('idle_through_five')
                            both = all(v not in r[3] for r in paths[1][:5])
                            if both:
                                labels.append('both_idle')
                            if v in paths[0][5][3]:
                                labels.append('flow_six')
                                if v in paths[0][6][4]:
                                    labels.append('needed_seven')
                                    if both:
                                        labels.append('both_then_needed')
                                        if len(g)>1:
                                            labels.append('several_then_needed')
                                        if not paths[1][-1][2]:
                                            labels.append('out')
                                            kept = tuple(q for q in g if {q, q+w} <= z)
                                            r = z | {v, v+w}
                                            if observe(r, w, kept+(v,))[0] and not observe(r, w, kept)[0]:
                                                labels.append('repair')
                                                if len(g)>1:
                                                    labels.append('several_repair')
                    for name in labels:
                        b[name] += len(wet)
                        marked.add(name)
                        if name not in ('born', 'multiple'):
                            first.setdefault(name, [list(wet[0]), v, i, j])
                for name in marked:
                    a[name] += len(wet)
        assert a == pairs and b == contacts and first == examples


def audit():
    audit_samples()
    audit_search()
    audit_cadence()
    audit_layouts()
