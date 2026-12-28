"""Read-only check. Independent of the census and intervention engines. Run without -O."""
from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path
import json

from replay import digit_engine, direct, full, patterns, points

if not __debug__:
    raise RuntimeError("Use python3.14 -B verify.py")
ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT/name).read_text())


def lines(name):
    return [json.loads(line) for line in (ROOT/name).read_text().splitlines()]


def coords(x):
    return list(map(list, sorted(x)))


def removals(s):
    return [s ^ (1 << h) for h in range(s.bit_length()) if s >> h & 1]


def bounds(x):
    return tuple(max(t)-min(t)+1 for t in zip(*x))


def subsets(s):
    masks = [0]
    for z in removals(s):
        masks += [m | (s ^ z) for m in masks]
    return masks


def triple(p, q):
    a, b, c = set(p), set(q), set(p) | set(q)
    before = None
    for t in range(33):
        if t == 1:
            assert not a & b & c
        if a == b == c:
            return t, before
        if c == a or c == b:
            before = before or [t, 'P' if c == a else 'Q']
        a, b, c = direct(a), direct(b), direct(c)
    raise ValueError


def pairinfo(s, p, q, w, final):
    def ok(v):
        return final.get(v) == final[s]

    def path(a, b):
        required = {a}
        for m in sorted(subsets(b)[1:], key=int.bit_count):
            if ok(a | m) and not required.isdisjoint(removals(a | m)):
                required.add(a | m)
        return s in required

    t, _ = triple(points(p, w), points(q, w))
    info = [s, p, q, t]
    info += [not any(ok(v) for v in subsets(x) if v != x) for x in (p, q)]
    info += [all(ok(s ^ v) for v in subsets(x)) for x in (q, p)]
    if w == 5:
        info.extend([path(p, q), path(q, p)])
    return info


def partitions(w, final):
    starts = Counter()
    ns = Counter()
    strict, loose = [], []
    # Step upwards through all nonempty submasks omitting the least bit.
    center = {s: x[1] for s, (name, x) in final.items() if name == 'blinker'}
    for s, (name, target) in final.items():
        if w == 5 and bounds(points(s, w)) != (4, 5):
            continue
        starts[name] += 1
        mask = s & (s-1)
        p = 0
        count = 0
        while p != mask:
            p = (p-mask) & mask
            q = s-p
            count += 1
            if final.get(p) == final[s] == final.get(q):
                strict.append(pairinfo(s, min(p, q), max(p, q), w, final))
            if w == 5 and name == 'blinker' and center.get(p) == target[1] == center.get(q):
                loose.append([s, min(p, q), max(p, q)])
        assert count == 2**(s.bit_count()-1)-1
        ns[name] += count
    return {k: [n, ns[k]] for k, n in starts.items()}, sorted(strict), sorted(loose)


def square():
    final = full(4)
    record = (ROOT/'square.txt').read_text().splitlines()
    assert record[0] == '4' and record[2] == f'rows {len(final)}'
    rows = []
    lookup = defaultdict(list)
    for s, (k, x) in final.items():
        ok = sum(final.get(v) == final[s] for v in removals(s))
        lookup[k, s.bit_count()].append(ok)
        rows.append([s, k, coords(x), ok])
    assert rows == list(map(json.loads, record[3:3+len(rows)]))
    den, hits, _ = partitions(4, final)
    assert record[3+len(rows)] == f'hits {len(hits)}'
    assert hits == list(map(json.loads, record[4+len(rows):]))
    templates = defaultdict(list)
    for s, (k, x) in final.items():
        if points(s, 4) in patterns_cache[k]:
            templates[k].append(s)
    cm = {k: [[0]*4 for _ in range(4)] for k in den}
    for s, k, _, good in rows:
        m = s.bit_count()
        group = lookup[k, m]
        guess = sum(group)-good > (len(group)-1)*m/2
        for v in removals(s):
            y = final.get(v) == final[s]
            contains = any(not a & ~v for a in templates[k])
            for j, pred in enumerate((True, False, guess, contains)):
                cm[k][j][[(1, 1), (1, 0), (0, 1), (0, 0)].index((pred, y))] += 1
    assert json.loads(record[1]) == {k: dict(starts=a, splits=b, cm=cm[k]) for k, (a, b) in den.items()}
    print('square', den, len(hits), len({r[0] for r in hits}), Counter(r[3] for r in hits),
          sum(r[-1] == 0 and r[1] == 'block' for r in rows), flush=True)


patterns_cache = {k: set() for k in patterns()}
for label, shapes in patterns().items():
    for g in shapes:
        h, w = bounds(g)
        for u in range(5-h):
            for v in range(5-w):
                patterns_cache[label].add(tuple((i+u, j+v) for i, j in g))


def wide():
    d = read('wide.json')
    final = full(5)
    ordered = sorted(set(final.values()), key=lambda r: tuple(reversed(r[1])))
    assert d['targets'] == [[k, coords(x)] for k, x in ordered]
    code = {r: i+1 for i, r in enumerate(ordered)}
    assert d['rows'] == [[s, code[x]] for s, x in final.items()]
    # Inclusion-exclusion on the four edges.
    edges = [{i for i in range(20) if divmod(i, 5)[j] == a}
             for j, a in ((0, 0), (0, 3), (1, 0), (1, 4))]
    span = sum((-1)**m * 2**(20-len(set().union(*group)))
               for m in range(5) for group in combinations(edges, m))
    den, hits, loose = partitions(5, final)
    success = {r[0] for r in hits}
    layers = defaultdict(lambda: [0]*4)
    exceptions = []
    for s, (k, x) in final.items():
        if k != 'block' or bounds(points(s, 5)) != (4, 5):
            continue
        keep = [v for v in removals(s) if final.get(v) == final[s]]
        group = 0 if s in success else 2
        counts = layers[s.bit_count()]
        counts[group] += int(not keep)
        counts[group+1] += 1
        if keep and not group:
            base = direct(points(s, 5))
            early = sum(direct(points(v, 5)) == base for v in keep)
            exceptions.append([s, early, len(keep)-early])
    assert d == dict(spanning=span, stats=den, targets=d['targets'], rows=d['rows'],
                     hits=hits, loose=loose, layers=[[n, layers[n]] for n in sorted(layers)],
                     exceptions=exceptions)
    print('wide', span, den, len(hits), len(success), Counter(r[3] for r in hits),
          'minimal', sum(r[4] and r[5] for r in hits), 'paths', sum(sum(r[8:]) for r in hits),
          'exceptions', len(exceptions), 'phase-free', len(loose), len({r[0] for r in loose}),
          Counter(final[p] == final[q] for s, p, q in loose), flush=True)
    return final


def library(final):
    found = set()
    for s, (k, x) in final.items():
        if k != 'blinker' or s.bit_count() > 7:
            continue
        if any(final.get(y) == final[s] for y in subsets(s)[:-1]):
            continue
        a, b = x[1]
        for flip in [False, True]:
            def move(pts):
                return tuple(sorted((j-b, i-a) if flip else (i-a, j-b) for i, j in pts))
            if move(x) == ((0, -1), (0, 0), (0, 1)):
                found.add(move(points(s, 5)))
    return sorted(found, key=lambda p: (len(p), p))


def alignment(final):
    d = read('aligned.json')
    stock = library(final)
    assert d['pool'] == list(map(coords, stock))
    h = {(0, -1), (0, 0), (0, 1)}
    v = direct(h)
    assert d['slow'] == [direct(p) != v for p in stock]
    advance, encode, unpack = digit_engine(80)
    assert all(max(abs(u), abs(w)) <= 7 for p in stock for u, w in p)
    H, V = encode(h), encode(v)

    def label(x):
        if not x:
            return '0'
        if x == H:
            return 'H'
        if x == V:
            return 'V'
        if x.bit_count() == 3 and bounds(unpack(x)) in ((1, 3), (3, 1)):
            return 'D'
        return 'X'

    def score(s):
        x = encode(s)
        early = None
        for t in range(2, 33, 2):
            y = advance(advance(x))
            if y == x:
                break
            x = y
            if t == 12:
                early = label(x)
        return (early or label(x)) + label(x)

    index = {p: i for i, p in enumerate(stock)}
    sym = [[index[tuple(sorted((a*r, b*c) for r, c in p))] for p in stock]
           for a, b in product((1, -1), repeat=2)]
    for p in stock:
        assert score(p) == 'HH'
    # Separate 48 x 48 board for the matched first-step interventions.
    jump, put, view = digit_engine(48)
    before = list(map(put, stock))
    once = list(map(jump, before))
    target = put(h)
    negative = []
    by_context = defaultdict(list)
    cache, hits, witness = {}, [], []
    tally = [Counter(), Counter()]
    unique = [{}, {}]
    count = 0
    masks = [sum(1 << (16*(i+7)+j+7) for i, j in p) for p in stock]
    groups = list(map(set, stock))
    for j, q in enumerate(groups):
        for i, p in enumerate(groups[:j]):
            if len(p) + len(q) > 13 or p & q:
                continue
            s = p | q
            a, b = sorted(bounds(s))
            if a <= 4 and b <= 5:
                continue
            # Horizontal final states are invariant under both reflections.
            key = min(tuple(sorted((op[i], op[j]))) for op in sym)
            if key not in cache:
                cache[key] = score(s)
            code = cache[key]
            assert d['codes'][count*2:count*2+2] == code
            count += 1
            for k in range(1 + (d['slow'][i] and d['slow'][j])):
                tally[k][code] += 1
                uid = masks[i] | masks[j]
                assert unique[k].setdefault(uid, code) == code
            by_context[i, once[j]].append(code[0])
            by_context[j, once[i]].append(code[0])
            if code[0] != 'H':
                ab = once[i] | once[j]
                nxt = jump(before[i] | before[j])
                if not ab & ~nxt and 1 <= (nxt ^ ab).bit_count() <= 4:
                    patch = view(nxt ^ ab)
                    ok = []
                    for n in range(2**len(patch)-1):
                        y = ab | put([cell for r, cell in enumerate(patch) if n >> r & 1])
                        for _ in range(11):
                            y = jump(y)
                        if y == target:
                            ok.append(n)
                    negative.append([i, j, len(patch), ok])
            if 'H' in code:
                t, pre = triple(p, q)
                assert (t <= 12) == (code[0] == 'H')
                hits.append([i, j, t])
                if t <= 12:
                    witness.append((i, j, t, pre))
    repeated = [v for v in by_context.values() if len(v) > 1]
    mixed = [v for v in repeated if 'H' in v and len(set(v)) > 1]
    counts = [len(by_context), len(repeated), len(mixed), sum('0' in v for v in mixed)]
    assert counts == [145410, 85736, 872, 464]
    from contexts import witness as check_witness
    check_witness(stock)
    print('context classes', counts)
    assert negative == lines('negative.jsonl')
    print('failure check', len(negative), sum(2**n-1 for _, _, n, _ in negative),
          Counter((n, 0 in good, any(good)) for _, _, n, good in negative))
    assert len(d['codes']) == 2*count and d['hits'] == hits
    assert set(d) == {'pool', 'slow', 'codes', 'hits'}
    for t, u in zip(tally, unique):
        print('aligned', sum(t.values()), t, len(u), Counter(u.values()), flush=True)
    print('merge', Counter(t for _, _, t in hits), flush=True)
    return stock, witness


def interventions(stock, witness):
    advance, encode, _ = digit_engine(48)
    h = encode([(0, -1), (0, 0), (0, 1)])

    def succeeds(s, age):
        if age:
            s = advance(s)
        for _ in range(6-age):
            y = advance(advance(s))
            if y == s:
                break
            s = y
        return s == h

    def masks(base, add, age):
        seq = sorted(add)
        out = []
        for n in range(1 << len(seq)):
            part = {x for i, x in enumerate(seq) if n >> i & 1}
            if succeeds(encode(base | part), age):
                out.append(n)
        return out

    def analyze(fixed, other):
        valid = masks(fixed, other, 0)
        top = 2**len(other)-1
        assert 0 in valid and top in valid
        seen, remaining = {top}, set(valid)
        while seen:
            node = seen.pop()
            remaining.remove(node)
            seen.update(remaining.intersection(removals(node)))
        return [valid, 0 not in remaining, len(valid) == top+1,
                len(set(removals(top)) & set(valid))]

    traces = []
    extras = [[], []]
    fragile = set()
    for i, j, t, pre in witness:
        p, q = set(stock[i]), set(stock[j])
        left, right = analyze(p, q), analyze(q, p)
        if left[-1]+right[-1] == 0:
            fragile.add(frozenset(p | q))
        u, v, s = direct(p), direct(q), direct(p | q)
        a, b, c = u & s, v & s, s-u-v
        assert not a & b
        hit = []
        for k, subset in enumerate([set(), a, b, a | b, c, a | c, b | c, s]):
            if succeeds(encode(subset), 1):
                hit.append(k)
        traces.append([i, j, t, left, right, list(map(len, (a, b, c))), hit, pre])
        if c:
            extras[int(hit != [1, 2, 7])].append(
                [i, j, (a | b) == (u | v), len(c), masks(a | b, c, 1)])
    assert lines('paths.jsonl') == traces
    assert lines('bridge.jsonl') == extras[0] and lines('controls.jsonl') == extras[1]
    print('routes', Counter(a[1]+b[1] for _, _, _, a, b, *_ in traces),
          'any order', sum(a[2]+b[2] for _, _, _, a, b, *_ in traces),
          'fragile', len(fragile), 'early', Counter(x[1] if x else '-' for *_, x in traces))
    print('groups', Counter((bool(g[2]), tuple(hit)) for *_, g, hit, pre in traces))
    for r in extras:
        print('patches', len(r), sum(2**n for _, _, _, n, _ in r),
              Counter((full, n, min(m.bit_count() for m in good)) for _, _, full, n, good in r))
    return len(traces)


if __name__ == '__main__':
    square()
    final = wide()
    stock, witness = alignment(final)
    size = interventions(stock, witness)
    from figure import render
    assert (ROOT/'example.svg').read_text() == render(stock)
    print('PASS 65536 + 1048576 starts,', len(stock), 'precursors,', size, 'exact pairs')
