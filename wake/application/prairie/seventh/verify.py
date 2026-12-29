"""Independent, read-only checks. Only standard library and adjacent data."""
from collections import Counter, defaultdict
from functools import cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

if not __debug__:
    raise RuntimeError("enable assertions for verification")
ROOT = Path(__file__).resolve().parent
HASHES = {
    'bridge.py': '9eb23ba73a6efddb8d21eada95e5530a6f7cc124161bafc3c744cc84a876c759',
    'capped.py': 'deb8b6dd1ceaa66b430b9cb0fc4a666fbde98bb44e2b3f30ed4ef6914bb32908',
    'cuts.py': 'a2e0d1e136df08b913be69f44b1e15fad809811d2e1ee508b7c8658997403154',
    'known.jsonl': 'aa122008d0f1affc662d353a474c8aebb92ba3bcda26eb7a482e6702e9e85603',
    'known.py': '24e5b20126c263c856e55915d27549c82e36cc2151ab4db49b5cce06024429d8',
    'labels.jsonl': 'd94ff8c099bc3af3f4d99e00367276369e1081be7105e332f0993805f87aaa10',
    'labels.py': 'a5b6de66af255591c79fb48bd512657224b1326f2a6bad03d80ef6894bfdeb8d',
    'lamp.jsonl': 'cd5e1cb0c3d3ea5a8e5f5f9073abe1eb890fad7933ac23afad6cf097e1013f50',
    'lamp.py': 'cd5acaf00c37dd6d69f900e246352227fd92188ed00df6b7ce2f254a96439f59',
    'machine.py': '05d94ae4e87d5d69527df777fffc53aa6f565930e4b6e2e1cc6cde193505891b',
    'matched.py': '62f61db91844ca4d4a34b5c1d015703322b66dc7df733d69f778e195892dfcbe',
    'probe.jsonl': '50dda69b900465b4fa6f650470aaa50302e9a2912923754f0a2ceb3dcdd76a14',
    'probe.py': 'd7e94f6fbb85dad31af0ef43b4248624a0d3028eaf1abc7001968a07a6c2f687',
    'skew.jsonl': '956d3e85d3a7e8b98f6ab59a78e339379d658d5324bf6c86ef8470030977b80c',
    'skew.py': '81b4218e13e3b56786723128956510ec68c31b182fb90dd375c06787523ec3e3',
    'stream.py': 'c5876c8d3b87cbef94f8f36116d2dde03955fa9f50370908dbcdeabf2e77ef55',
    'stress.jsonl': '519125f727ef2fe4ef23e09a389713078ed8598b210ae90201e3a463efe642ad',
    'stress.py': '220f4f6355d6a0f91523f69807f9a267f3db0493c5842474393f471283a290ab',
}


def data(name):
    with (ROOT / (name + '.jsonl')).open(encoding='utf-8') as stream:
        for line in stream:
            yield json.loads(line)


def holes(group):
    # Label each non-dock by the number of steps to reach it.
    path = [0]
    for length in group:
        assert length >= 2
        path += list(range(len(path), len(path) + length)) + [0]
    return tuple(path)


@cache
def rack_order(groups):
    """Use a separate item number for each initial occupied slot. Gaps
    at group boundaries are unused indices, never valid slot readings."""
    initial, final = [0], [0]
    for length in groups:
        cells = list(range(len(initial), len(initial)+length))
        initial.extend(cells + [0])
        final.extend(cells[1:] + cells[:1] + [0])
    return tuple(initial), tuple(final)


def audit(x, y, capacity, words, mode=None):
    """Compile a table independently, then run on individual labelled loads.
    Empty and held observations use separate dictionaries. A held lookup
    cannot read the pickup source, the previous empty slot or progress.
    """
    a, b = holes(x), holes(y)
    lanes = (a, b, range(capacity+1))
    free, held = {}, {}
    for p, word in words.items():
        assert 0 <= p <= capacity
        steps = [0, 0, 0]
        for letter in word:
            i, j, t = steps
            ready = t < p
            spots = a[i], b[j], t
            d = 'XYT'.index(letter)
            steps[d] += 1
            move = d, lanes[d][steps[d]]
            key = spots, ready
            assert free.setdefault(key, move) == move
            # The held lane vanishes. The two others retain their slots.
            view = (d, spots[(d+1) % 3], spots[(d+2) % 3],
                    ready if not mode and d != 2 else None)
            assert held.setdefault(view, spots[d]) == spots[d]
        assert steps == [len(a)-1, len(b)-1, p]
        assert free.setdefault(((0, 0, p), False), None) is None
    if mode:
        plain, tests = {}, {}
        for (spots, ready), action in free.items():
            if spots in plain and action != plain[spots]:
                off = free[spots, False]
                on = free[spots, True]
                if mode == 'gate':
                    assert on[0] == 2 and (off is None or off[0] != 2)
                tests[spots] = (off, on)
                del plain[spots]
            else:
                plain[spots] = action
        assert sorted(t for _, _, t in tests) == sorted(words)[:-1]

    before_x, after_x = rack_order(tuple(x))
    before_y, after_y = rack_order(tuple(y))
    n = calls = 0
    for p, word in words.items():
        racks = list(before_x), list(before_y), list(range(capacity+1))
        indexes = [0, 0, 0]
        empty = [0, 0, 0]
        called = []
        for letter in word+'.':
            spots = tuple(empty)
            ready = empty[2] < p
            if not mode:
                hit = free[spots, ready]
            elif spots in tests:
                hit = tests[spots][ready]
                called.append(empty[2])
            else:
                hit = plain[spots]
            if letter == '.':
                assert hit is None
                break
            d, src = hit
            indexes[d] += 1
            assert letter == 'XYT'[d] and src == lanes[d][indexes[d]]
            load = racks[d]
            cargo, load[src] = load[src], 0
            assert cargo != 0
            # Restart with the visible holes of the two *other* lanes.
            key = (d, empty[(d+1) % 3], empty[(d+2) % 3],
                   empty[2] < p if not mode and d != 2 else None)
            dst = held[key]
            assert dst == empty[d] and not load[dst]
            load[dst] = cargo
            empty[d] = src
            n += 2
        assert tuple(racks[0]) == after_x and tuple(racks[1]) == after_y
        assert racks[2] == list(range(1, p+1))+[0]+list(range(p+1, capacity+1))
        if mode:
            assert called == [q for q in sorted(words)[:-1] if q <= p]
            calls += len(called)
    return (n, calls) if mode else n


def reverse_counts(x, y, mode, budget):
    """Cut backwards at each T. Walk all valid alternating segments.
    Use actual live labels rather than forward bit masks.
    """
    a, b = holes(x), holes(y)
    m, n = len(a)-1, len(b)-1

    @cache
    def tails(i, j):
        origin = a[i], b[j]
        out = [(i, j, ())]
        for first in (0, 1):
            if mode == 'beat' and first != ((i+j-1) % 2):
                continue
            seen = {origin}
            grips = (set(), set())
            u, v = i, j
            path = []
            d = first
            while (u, v)[d]:
                witness = (b[v], a[u])[d]
                if witness in grips[d]:
                    break
                grips[d].add(witness)
                u -= d == 0
                v -= d == 1
                pair = a[u], b[v]
                if pair in seen:
                    break
                path.append(pair)
                seen.add(pair)
                out.append((u, v, tuple(path)))
                d = 1-d
        return out

    live = 0

    @cache
    def solve(i, j, cuts, prev):
        nonlocal live
        live += 1
        if live > budget:
            raise RuntimeError("reverse state limit")
        scores = Counter()
        for u, v, path in tails(i, j):
            if mode == 'full' and any(
                z in prev and not (u == v == 0 and h == len(path)-1)
                for h, z in enumerate(path)
            ):
                continue
            if u == v == 0:
                scores[0] += 1
            pair = a[u], b[v]
            if pair in cuts:
                continue

            def relevant(s):
                return frozenset((f, g) for f, g in s
                                 if (f == 0 or f == a[u]) and (g == 0 or g == b[v]))

            prior = relevant(prev.union(path)) if mode == 'full' else frozenset()
            older = solve(u, v, relevant(cuts | {pair}), prior)
            for shipments, ways in older.items():
                scores[shipments + 1] += ways
        return scores

    start = frozenset({(0, 0)}) if mode == 'full' else frozenset()
    counts = solve(m, n, frozenset(), start)
    assert not counts or max(counts) <= m + n + 1
    values = [counts[i] for i in range(m+n+2)]
    cost = live + tails.cache_info().currsize
    assert cost <= budget
    tails.cache_clear()
    solve.cache_clear()
    return values, cost


def check_known():
    rows = iter(data('known'))
    front = back = units = steps = common = 0
    good, total = Counter(), Counter()
    for k in range(1, 6):
        for g in product((2, 3), repeat=k):
            row = next(rows)
            assert tuple(row['groups']) == g
            m = 2*sum(t+1 for t in g)
            units += m+2
            for mode in ('all', 'beat', 'full'):
                counts, added = reverse_counts(g, g, mode, 30_000_000 - back)
                back += added
                front += row['states'][mode]
                assert row[mode] == counts, (g, mode, row[mode], counts)
                total[mode] += sum(counts)
                good[mode] += sum(n > 0 for n in counts)
            assert len(row['words']) == m+2
            assert row['miss_all'] == [p for p, v in enumerate(row['all'])
                                       if bool(v) != (2*k <= p*3 and p <= m)]
            assert row['miss_beat'] == [p for p, v in enumerate(row['beat'])
                                        if bool(v) != (k <= p <= m-k+1)]
            used = 0
            for p, w in enumerate(row['words']):
                assert (w is not None) == bool(row['all'][p])
                if w is not None:
                    used += audit(g, g, m+1, {p:w})
            lo = next(t for t, v in enumerate(row['all']) if v)
            w = row['common']
            assert (w is not None) == bool(row['full'][lo])
            if w is not None:
                common += 1
                assert w.count('T') == lo
                q = holes(g)
                u = v = 0
                cuts = set()
                pairs = [(0, 0)]
                for c in w:
                    if c == 'T':
                        cuts.add(u+v)
                    else:
                        u += c == 'X'
                        v += c == 'Y'
                        pairs.append((q[u], q[v]))
                assert len(set(pairs)) == m
                base = list(w.replace('T', ''))
                for p in range(lo, m+1):
                    candidate = ''.join(('T' if h in cuts else '') + c
                                        for h, c in enumerate(base + ['']))
                    used += audit(g, g, m+1, {p:candidate})
                    if p < m:
                        seen = {pairs[t] for t in cuts}
                        cuts.add(max(t for t, z in enumerate(pairs) if z not in seen))
            assert used == row['half']
            steps += used
    assert next(rows, None) is None and units == 1930
    assert max(front, back) <= 30_000_000 and steps <= 20_000_000
    print('known', units, 'supported', dict(good), 'words', dict(total),
          'common', common, 'states', front, back, 'half', steps)


def marked_orders():
    for k in range(1, 7):
        yield from product([2, 3], repeat=k)
    for k in range(7, 13):
        yield (2,)*k
        yield (3,)*k
        yield tuple(2 + 3*(i % 2) for i in range(k))
        yield tuple(5 - 3*(i % 2) for i in range(k))


def check_stress():
    rows = iter(data('stress'))
    front = back = units = steps = mismatch = 0
    good = Counter()
    for g in marked_orders():
        k = len(g)
        if k <= 5:
            continue
        row = next(rows)
        assert tuple(row['groups']) == g
        m = 2*sum(t+1 for t in g)
        units += m+2
        for mode in ('all', 'full'):
            counts, added = reverse_counts(g, g, mode, 50_000_000 - back)
            back += added
            front += row['states'][mode]
            assert row[mode] == counts
            good[mode] += sum(n > 0 for n in counts)
        assert len(row['words']) == m+2
        assert row['miss_all'] == [p for p, v in enumerate(row['all'])
                                   if bool(v) != (2*k <= p*3 and p <= m)]
        fp = next(t for t, count in enumerate(row['full']) if count)
        assert row['miss_full'] == (fp != k-1)
        mismatch += fp != k-1
        used = 0
        for p, word in enumerate(row['words']):
            assert (word is not None) == bool(row['all'][p])
            if word:
                used += audit(g, g, m+1, {p:word})
        w = row['first_full']
        used += audit(g, g, m+1, {fp:w})
        path = holes(g)
        i = j = 0
        seen = {(0, 0)}
        for c in w.replace('T', ''):
            i += c == 'X'
            j += c == 'Y'
            seen.add((path[i], path[j]))
        assert len(seen) == m
        if k == 6:
            assert row['all'][4] == 2 and row['full'][4] == 0
            i = j = 0
            dock = []
            for c in row['words'][4].replace('T', ''):
                i += c == 'X'
                j += c == 'Y'
                if not path[i] and not path[j]:
                    dock.append(i+j)
            assert dock == [2*sum(t+1 for t in g[:3]), m]
        assert used == row['half']
        steps += used
    assert next(rows, None) is None
    assert max(front, back) <= 50_000_000 and steps <= 20_000_000
    print('stress', units, 'supported', dict(good), 'k-1 misses', mismatch,
          'states', front, back, 'half', steps)
    return back, steps


def exact_bounds(x, y, budget):
    """All lower endpoints at once. Enumerate valid segments, never use a
    conjectured lower or upper bound. An endpoint of None means impossible.
    """
    a, b = holes(x), holes(y)
    m, n = len(a)-1, len(b)-1

    @cache
    def pieces(i, j):
        out = [('', i, j)]
        for first in (0, 1):
            s, u, v = '', i, j
            area = {(a[i], b[j])}
            seen = set()
            d = first
            while (u, v)[d] < (m, n)[d]:
                grip = d, (b[v], a[u])[d]
                if grip in seen:
                    break
                seen.add(grip)
                u += d == 0
                v += d == 1
                if (a[u], b[v]) in area:
                    break
                area.add((a[u], b[v]))
                s += 'XY'[d]
                out.append((s, u, v))
                d = 1-d
        return sorted(out)

    # At a T cut, previous T observations survive until one component
    # becomes unreachable. Those observations are literal pairs of slots.
    @cache
    def children(i, j, past):
        edges, stop = [], []
        for s, u, v in pieces(i, j):
            if (u, v) == (m, n):
                stop.append(s)
            pair = a[u], b[v]
            if pair in past:
                continue
            live = frozenset((f, g) for f, g in past
                             if (f == 0 or f == a[u]) and (g == 0 or g == b[v]))
            edges.append((s+'T', (u, v, live | {pair})))
        return sorted(edges), min(stop, default=None)

    nodes = 0

    @cache
    def solve(i, j, past):
        nonlocal nodes
        nodes += 1
        if nodes > budget:
            raise RuntimeError("joint state limit")
        edges, stop = children(i, j, past)
        spans = [0 if stop is not None else -1]
        for _, child in edges:
            more = solve(*child)
            if stop is not None and more[0] >= 0:
                spans[0] = max(spans[0], more[0]+1)
            if len(spans) < len(more)+1:
                spans.extend([-1]*(len(more)+1-len(spans)))
            for t, far in enumerate(more, 1):
                if far != -1 and far+1 > spans[t]:
                    spans[t] = far+1
        return spans

    root = 0, 0, frozenset()
    width = solve(*root)
    assert len(width) <= m+n+2
    ends = [None if t < 0 else t for t in width] + [None]*(m+n+2-len(width))

    def sample(p):
        state, parts = root, []
        while p:
            edges, _ = children(*state)
            for piece, child in edges:
                tail = solve(*child)
                if p <= len(tail) and tail[p-1] != -1:
                    parts.append(piece)
                    state, p = child, p-1
                    break
            else:
                raise AssertionError("no first segment")
        return ''.join(parts) + children(*state)[1]

    examples = [None if r is None else sample(p) for p, r in enumerate(ends)]
    cost = nodes + pieces.cache_info().currsize
    assert cost <= budget
    for f in (solve, children, pieces):
        f.cache_clear()
    return ends, examples, cost


def check_lamp(back, steps):
    rows = iter(data('lamp'))
    observed = iter(list(data('known')) + list(data('stress')))
    totals = Counter()
    groups = 0
    for g in marked_orders():
        row, ref = next(rows), next(observed)
        assert tuple(row['groups']) == g == tuple(ref['groups'])
        groups += 1
        m = 2*sum(t+1 for t in g)
        intervals = (m+2)*(m+3)//2
        totals['intervals'] += intervals
        exact, examples, cost = exact_bounds(g, g, 50_000_000-back)
        back += cost
        assert row['right'] == exact, (g, row['right'], exact)
        assert ref['words'] == examples, g
        assert len(row['word']) == len(row['separate']) == len(row['merge']) == m+2
        # Two single policies must agree through the shorter one's last T.
        # After that T the lamp signals the split. Check every pair.
        prefix = [s[:s.rfind('T')+1] if s else None for s in examples]
        used = 0
        for left, right in enumerate(exact):
            separate = merge = None
            if right is not None:
                for h in range(left, len(examples)):
                    if examples[h] is None:
                        break
                    separate = h
                    if (h == left or merge == h-1) and all(
                        examples[h].startswith(prefix[d]) for d in range(left, h)
                    ):
                        merge = h
                word = row['word'][left]
                assert word.count('T') == right
                plans = {}
                for t in range(right, left-1, -1):
                    plans[t] = word
                    i = word.rindex('T')
                    word = word[:i]+word[i+1:]
                used += audit(g, g, m+1, plans)
            else:
                assert row['word'][left] is None
            assert row['merge'][left] == merge and row['separate'][left] == separate
            for key in ('right', 'separate', 'merge'):
                r = row[key][left]
                totals[key] += 0 if r is None else r-left+1
        assert row['half'] == used
        steps += used
        # A spaced set is a packing of pairwise incompatible totals
        # if the terminal-segment spread bound in the proof holds.
        low = next(p for p, v in enumerate(exact) if v is not None)
        labels = row['labels']
        assert all(exact[u] >= v >= u for u, v in labels)
        assert [t for u, v in labels for t in range(u, v+1)] == list(range(low, m+1))
        packing = range(low, m+1, 2*g[-1]+2)
        assert len(labels) == len(packing)
        totals['labels'] += len(labels)
    assert next(rows, None) is None and next(observed, None) is None
    assert back <= 50_000_000 and steps <= 20_000_000
    print('lamp', groups, dict(totals), 'including stress states', back, 'half', steps)


def surveys():
    for k in range(2, 8):
        for s in range(1, k):
            for x in product((2, 3), repeat=s):
                for y in product((2, 3), repeat=k-s):
                    yield 'grid', x, y
    for y in ((2,), (3,), (2, 2), (2, 3), (3, 2), (2, 5, 2)):
        for k in range(sum(y)+1, 2*sum(y)+len(y)+4):
            yield 'edge', (2,)*k, y
            yield 'edge', ((5, 2)*k)[:k], y


def profiles(x, y, budget, need_insert=True):
    """Independent reverse search over possible sets of stopping counts.

    For each precise number of T moves, keep every inclusion-maximal set
    of earlier totals that could have branched and completed. No formula
    for intervals, skipped points or capacity is used.
    """
    a, b = holes(x), holes(y)
    m, n = len(a)-1, len(b)-1
    size = m+n+2

    @cache
    def rewind(i, j):
        pending = [(i, j, set(), set())]
        choices = []
        while pending:
            u, v, later, grips = pending.pop()
            now = a[u], b[v]
            if now in later:
                continue
            choices.append((u, v, frozenset(later)))
            if u and (0, b[v]) not in grips:
                pending.append((u-1, v, later | {now}, grips | {(0, b[v])}))
            if v and (1, a[u]) not in grips:
                pending.append((u, v-1, later | {now}, grips | {(1, a[u])}))
        return choices

    finish = {(i, j) for i, j, _ in rewind(m, n)}
    radius = max(m+n-i-j for i, j in finish)
    used = 0

    def filter_pairs(u, v, pairs):
        return frozenset((f, g) for f, g in pairs
                         if (not f or f == a[u]) and (not g or g == b[v]))

    @cache
    def history(i, j, forbidden):
        nonlocal used
        table = defaultdict(list)
        for u, v, _ in rewind(i, j):
            if u == v == 0:
                table[0] = [0]
            pair = a[u], b[v]
            if pair in forbidden:
                continue
            earlier = history(u, v, filter_pairs(u, v, forbidden | {pair}))
            for count, masks in earlier.items():
                d = count+1
                flag = (1 << d) if (u, v) in finish else 0
                for smaller in masks:
                    trial = smaller | flag
                    if any((old | trial) == old for old in table[d]):
                        continue
                    table[d] = [old for old in table[d] if (old | trial) != trial]
                    table[d].append(trial)
        used += 1 + sum(map(len, table.values()))
        if used > budget:
            raise RuntimeError("profile budget")
        return dict(table)

    complete = history(m, n, frozenset())
    result = {c:[None]*size for c in 'HEGN'}
    pairs = [set() for _ in range(size)]
    for h, masks in complete.items():
        assert h > 0 and h < size
        for mask in masks:
            assert (mask >> h) == 1
            for l in range(1, h+1):
                if not (mask & (1 << l)):
                    continue
                pairs[l].add(h)
                missing = (((1 << (h-l+1))-1) << l) & ~mask
                second = 1 << (l+1)
                for code, fits in [('E', True), ('H', not missing),
                                   ('G', h != l+1 and missing in (0, second)),
                                   ('N', not (missing & second))]:
                    if fits:
                        result[code][l] = max(h, result[code][l] or 0)
    if need_insert:
        # Try every subset of future suffix pairs which could have been
        # observed earlier. All other pairs are free by construction.
        ins = [None]*size
        for u, v, later in rewind(m, n):
            here = a[u], b[v]
            possible = sorted(filter_pairs(u, v, later))
            for bits in range(1 << len(possible)):
                marked = {s for h, s in enumerate(possible) if (bits >> h) & 1}
                extra = len(later)-len(possible)+len(marked)
                for p in history(u, v, frozenset(marked | {here})):
                    ins[p+1] = max(ins[p+1] or 0, p+1+extra)
        result['I'] = ins
    used += rewind.cache_info().currsize
    assert used <= budget
    history.cache_clear()
    rewind.cache_clear()
    return result, radius, complete, pairs, used


def check_skew():
    rows = iter(data('skew'))
    seen = set()
    counts = Counter()
    for batch, x, y in surveys():
        row = next(rows)
        assert (row['batch'], tuple(row['x']), tuple(row['y'])) == (batch, x, y)
        assert row['repeat'] == ((x, y) in seen)
        seen.add((x, y))
        result, rad, complete, ends, states = profiles(x, y, 50_000_000-counts['back'])
        counts['back'] += states
        counts['front'] += row['states']
        assert row['R'] == rad
        for tag, series in result.items():
            assert row[tag] == series, (x, y, tag, row[tag], series)
        k, j, s, t = len(x), len(y), sum(x), sum(y)
        m, n = k+s, j+t
        q = m+n
        feasible = sorted(complete)
        counts['rows'] += 1
        counts['orders'] += q+2
        counts['valid'] += len(feasible)
        counts['intervals'] += (q+2)*(q+3)//2
        counts['no_solution'] += not feasible
        base = [p for p in range(1, q+2)
                if m <= n+p+1 and n <= m+p+1 and p <= q and p <= q+1-k+t and p <= q+1-j+s]
        assert row['false_allow'] == sorted(set(base)-set(feasible))
        assert row['false_deny'] == sorted(set(feasible)-set(base))
        counts['false_allow'] += len(row['false_allow'])
        counts['false_deny'] += len(row['false_deny'])
        r = max(k-t, j-s)
        if r > 1:
            small = min(m, n)
            expected = [i for i in range(q+2)
                        if r <= small+2 and q-2*small-1 <= i <= q+3-2*r]
            assert not row['offline_error'] and expected == feasible
        else:
            assert not row['offline_error'] and feasible == list(range(feasible[0], q+1))
        assert row['radius_error'] == [l for l in feasible
                                       if row['H'][l] != min(feasible[-1], l+rad)]
        counts['radius_errors'] += len(row['radius_error'])
        assert not row['lamp_error']
        contracts = []
        if feasible:
            left, last = feasible[0], feasible[-1]
            contracts += [('first', list(range(left, row['H'][left]+1))), ('last', [last])]
        for l in feasible:
            h, e = row['H'][l], row['E'][l]
            assert row['I'][l] == h and h <= e <= h+1
            assert sorted(ends[l]) == list(range(l, e+1))
            counts['H'] += h-l+1
            counts['E'] += e-l+1
            if e > h:
                assert row['G'][l] == e and row['N'][l] < e
                contracts.append(('pair', [l, e]))
                contracts.append(('skip', [l]+list(range(l+2, e+1))))
        assert len(row['families']) == len(contracts)
        used = 0
        for (label, entries), (name, totals) in zip(row['families'], contracts):
            assert label == name and [p for p, w in entries] == totals
            used += audit(x, y, q+1, dict(entries))
        assert used == row['half']
        counts['half'] += used
    assert next(rows, None) is None
    assert max(counts['back'], counts['front']) <= 50_000_000 and counts['half'] <= 20_000_000
    print('skew', len(seen), 'distinct', dict(counts))


def label_jobs():
    seen = set()
    for _, x, y in surveys():
        if (x, y) not in seen:
            seen.add((x, y))
            yield 'old', x, y
    for d in [*range(4, 19), 23, 31]:
        yield 'long', (2, 2, d-1), (d,)


def remove_last(word, keep):
    out = []
    for letter in word:
        if letter == 'T':
            if not keep:
                continue
            keep -= 1
        out.append(letter)
    assert keep == 0
    return ''.join(out)


def fill(x, y, seed, p):
    """Independent earliest-site insertion, including a possible initial T."""
    locations = []
    cuts = set()
    a, b = holes(x), holes(y)
    i = j = 0
    for c in seed+'.':
        if c == 'T':
            assert i+j not in cuts
            cuts.add(i+j)
            continue
        locations.append((a[i], b[j]))
        i += c == 'X'
        j += c == 'Y'
    held = {locations[t] for t in cuts}
    assert len(held) == len(cuts) <= p
    for t, spot in enumerate(locations):
        if len(cuts) == p:
            break
        if spot not in held:
            cuts.add(t)
            held.add(spot)
    assert len(cuts) == p
    letters = list(seed.replace('T', ''))
    for t in sorted(cuts, reverse=True):
        letters.insert(t, 'T')
    return ''.join(letters)


def range_bits(start, end):
    return (1 << (end+1)) - (1 << start)


def cover_oracle(support, result, exhaustive, budget):
    """Minimize arbitrary set cover. The label containing the least
    outstanding total can use any realizable support, possibly with holes.
    """
    values = sorted(support)
    universe = sum(1 << p for p in values)
    options = defaultdict(set)
    for possible in support.values():
        for mask in possible:
            for p in values:
                if mask & (1 << p):
                    options[p].add(mask)
    states = 0

    @cache
    def minimum(request):
        nonlocal states
        states += 1
        if states > budget:
            raise RuntimeError("label state limit")
        if not request:
            return 0
        first = (request & -request).bit_length()-1
        return 1 + min(minimum(request & ~s) for s in options[first])

    def compare(request):
        exact = minimum(request)
        sizes = []
        bad = 0
        for method in ('choice', 'H', 'E'):
            remain, count = request, 0
            while remain:
                least = remain & -remain
                p = least.bit_length()-1
                tag = method
                if method == 'choice':
                    tag = 'H' if remain & (least << 1) else 'E'
                take = remain & ((1 << (result[tag][p]+1))-1)
                admitted = any(take & ~s == 0 for s in support[take.bit_length()-1])
                if not admitted:
                    assert method == 'E'
                    bad = 1
                remain ^= take
                count += 1
            sizes.append(count)
        assert exact == sizes[0], (request, sizes, exact)
        return tuple(sizes+[bad])

    whole = list(compare(universe))
    hist = Counter()
    if exhaustive:
        sub = universe
        while sub:
            hist[compare(sub)] += 1
            sub = (sub-1) & universe
        assert sum(hist.values()) == (1 << len(values))-1
    minimum.cache_clear()
    return whole, [list(k)+[v] for k, v in sorted(hist.items())], states


def check_labels():
    rows = iter(data('labels'))
    totals = Counter()
    for kind, x, y in label_jobs():
        row = next(rows)
        assert (row['kind'], tuple(row['x']), tuple(row['y'])) == (kind, x, y)
        res, _, family, _, cost = profiles(x, y, 50_000_000-totals['back'], False)
        totals['front'] += row['states']
        totals['back'] += cost
        totals['cases'] += 1
        totals['long'] += kind == 'long'
        m, n = sum(x)+len(x), sum(y)+len(y)
        capacity = m+n+1
        if not family:
            assert not (row['base'] or row['low'] or row['runs'] or row['jumps']
                        or row['blocks'] or row['subsets'] or row['half'])
            assert max(len(x)-sum(y), len(y)-sum(x)) > min(m, n)+2
            continue
        vals = sorted(family)
        lo, hi = vals[0], vals[-1]
        assert vals == list(range(lo, hi+1))
        totals['feasible'] += len(vals)
        if kind == 'long':
            assert all(res['H'][p]+1 == res['E'][p] == m+n for p in [6, 7])
        assert len(row['runs']) == len(vals)
        used = 0
        spans = dict(zip(vals, row['runs']))
        for left, w in spans.items():
            right = w.count('T')
            assert res['H'][left] == right
            plans = {p:remove_last(w, p) for p in range(left, right+1)}
            used += audit(x, y, capacity, plans)
        assert row['low'] == remove_last(spans[lo], lo)
        assert [e[0] for e in row['jumps']] == [p for p in vals if res['H'][p] < res['E'][p]]
        for left, short, long in row['jumps']:
            right = res['E'][left]
            assert right == res['H'][left]+1 == long.count('T')
            plans = {left:short}
            plans.update((p, remove_last(long, p)) for p in range(left+2, right+1))
            used += audit(x, y, capacity, plans)
            totals['jumps'] += 1
        start = row['base'].count('T')
        if max(len(x)-sum(y), len(y)-sum(x)) >= 2:
            assert start == lo == abs(m-n)-1
        else:
            assert start == m+n-2*max(len(x), len(y))
        assert lo <= start <= hi and max(vals) == hi
        for p in vals:
            seed = row['low'] if p < start else row['base']
            w = fill(x, y, seed, p)
            if p == start:
                assert w == seed
            used += audit(x, y, capacity, {p:w})
        assert [p for block in row['blocks'] for p in block] == vals
        for block in row['blocks']:
            assert block[-1] == res['H'][block[0]]
            plans = {p:remove_last(spans[block[0]], p) for p in block}
            used += audit(x, y, capacity, plans)
        assert used == row['half']
        totals['half'] += used
        exhaustive = kind == 'old' and len(vals) <= 13
        whole, hist, cost = cover_oracle(family, res, exhaustive, 50_000_000-totals['back'])
        totals['back'] += cost
        assert whole == row['whole'] and whole[0] == len(row['blocks'])
        assert hist == row['subsets']
        totals['tags'] += whole[0]
        totals['whole_bad_E'] += whole[-1]
        totals['whole_short_E'] += whole[2] < whole[0]
        totals['exhaustive'] += exhaustive
        for a, b, c, bad, count in hist:
            totals['subsets'] += count
            totals['extra_H'] += count*(b > a)
            totals['bad_E'] += count*bad
            totals['short_E'] += count*(c < a)
    assert next(rows, None) is None
    assert totals['subsets'] == 276940 and totals['exhaustive'] == 580
    assert totals['half'] <= 20_000_000 and max(totals['back'],totals['front']) <= 50_000_000
    print('labels', dict(totals))


def interface_profiles(x, y, budget):
    """Enumerate backwards, retaining actual put actions in each segment.
    At a decision to end after an earlier T, a shorter order may use any
    compatible finish. This calculation has no interval or gap rule.
    """
    a, b = holes(x), holes(y)
    m, n = len(a)-1, len(b)-1

    @cache
    def traces(i, j):
        out = []
        pending = [(i, j, set(), {}, '')]
        while pending:
            u, v, past, puts, string = pending.pop()
            spot = a[u], b[v]
            if spot in past:
                continue
            out.append((u, v, string, puts))
            if u and ('X', b[v]) not in puts:
                moves = puts | {('X', b[v]):a[u-1]}
                pending.append((u-1, v, past | {spot}, moves, 'X'+string))
            if v and ('Y', a[u]) not in puts:
                moves = puts | {('Y', a[u]):b[v-1]}
                pending.append((u, v-1, past | {spot}, moves, 'Y'+string))
        return out

    finish = defaultdict(list)
    for i, j, word, puts in traces(m, n):
        finish[i, j].append((word, puts))

    @cache
    def options(i, j):
        out = []
        for u, v, part, puts in traces(i, j):
            lamp = gate = False
            for tail, effects in finish[u, v]:
                lamp |= all(effects.get(k, action) == action for k, action in puts.items())
                gate |= tail.startswith(part)
            out.append((u, v, lamp, gate))
        return out

    visited = 0

    @cache
    def earlier(i, j, forbidden):
        nonlocal visited
        answers = (defaultdict(set), defaultdict(set))
        for u, v, lamp, gate in options(i, j):
            if u == v == 0:
                for table in answers:
                    table[0].add(0)
            mark = a[u], b[v]
            if mark in forbidden:
                continue
            remaining = frozenset((f, g) for f, g in forbidden
                                  if f in (0, a[u]) and g in (0, b[v]))
            prefix = earlier(u, v, remaining | {mark})
            for table, old, flag in zip(answers, prefix, (lamp, gate)):
                for count, supports in old.items():
                    bit = (1 << (count+1)) if flag else 0
                    table[count+1].update(s | bit for s in supports)
        for table in answers:
            for k, masks in table.items():
                table[k] = {s for s in masks if not any(t != s and t & s == s for t in masks)}
            visited += 1+sum(map(len, table.values()))
        if visited > budget:
            raise RuntimeError("interface state limit")
        return answers

    lamp, gate = earlier(m, n, frozenset())
    visited += traces.cache_info().currsize
    for method in (traces, options, earlier):
        method.cache_clear()
    return {'lamp':dict(lamp), 'gate':dict(gate)}, visited


def exact_partitions(values, allowed):
    """All subsets and all caps. Try every legal block containing the
    least outstanding total. No ordering or swap assumption.
    """
    n = len(values)
    size = 1 << n
    real = [0]*size
    single = [False]*size
    single[0] = True
    cost = [[0]*(n+1) for _ in range(size)]
    for mask in range(1, size):
        pivot = mask & -mask
        real[mask] = real[mask ^ pivot] | (1 << values[pivot.bit_length()-1])
        last = values[mask.bit_length()-1]
        single[mask] = any(not (real[mask] & ~support) for support in allowed[last])
        card = mask.bit_count()
        row = cost[mask]
        if single[mask]:
            # Every subset of a valid block is valid. Only capacity binds.
            for c in range(1, n+1):
                row[c] = (card+c-1)//c
        else:
            row[1:] = [card]*n
            other = mask ^ pivot
            subset = other
            while True:
                block = subset | pivot
                if single[block]:
                    tail = cost[mask ^ block]
                    for c in range(max(2,block.bit_count()), card+1):
                        row[c] = min(row[c], 1+tail[c])
                if not subset:
                    break
                subset = (subset-1) & other
            row[card+1:] = [row[card]]*(n-card)
    return cost, single, (n+1)*size


def plain_groups(request, cap, values, single):
    blocks = []
    while request:
        rest, block = request, 0
        while rest and block.bit_count() < cap:
            first = rest & -rest
            if not single[block | first]:
                break
            block |= first
            rest ^= first
        assert block
        blocks.append([v for h, v in enumerate(values) if block & (1 << h)])
        request ^= block
    return blocks


def check_partition(groups, request, cap, family):
    assert sorted(t for block in groups for t in block) == request
    for block in groups:
        assert block == sorted(block) and 0 < len(block) <= cap
        real = sum(1 << p for p in block)
        assert any(not (real & ~mask) for mask in family[block[-1]])


def check_probe():
    records, lab = iter(data('probe')), iter(data('labels'))
    totals = Counter()
    for kind, x, y in label_jobs():
        row, ref = next(records), next(lab)
        assert all(row[k] == ref[k] for k in ('kind','x','y'))
        assert (row['kind'], tuple(row['x']), tuple(row['y'])) == (kind, x, y)
        totals['front'] += row['states']
        observed, visited = interface_profiles(x, y, 50_000_000-totals['back'])
        totals['back'] += visited
        values = sorted(observed['lamp'])
        assert values == sorted(observed['gate'])
        assert len(values) == len(ref['runs'])
        normal = dict(zip(values, ref['runs']))
        extra = {l:(short, long) for l, short, long in ref['jumps']}
        assert list(extra) == [edge['left'] for edge in row['edges']]
        # Compare entire families of admitted subsets, including holes.
        for mode in ('lamp', 'gate'):
            for h, actual in observed[mode].items():
                expected = set()
                for l in values:
                    if l > h:
                        break
                    if normal[l].count('T') >= h:
                        expected.add(range_bits(l, h))
                    elif mode == 'lamp' and l in extra and extra[l][1].count('T') == h:
                        expected.add(range_bits(l, h) ^ (1 << (l+1)))
                assert actual == {s for s in expected if not any(
                    s != q and s & q == s for q in expected)}, (mode, x, y, h, actual, expected)

        capacity = sum(x)+len(x)+sum(y)+len(y)+1
        half = 0
        uses, tables = Counter(), Counter()

        def test(block, mode):
            nonlocal half
            left = block[0]
            if block[-1] <= normal[left].count('T'):
                cases = {p:remove_last(normal[left], p) for p in block}
            else:
                assert mode == 'lamp' and left+1 not in block
                low, high = extra[left]
                cases = {p:low if p == left else remove_last(high,p) for p in block}
            steps, checks = audit(x, y, capacity, cases, mode)
            half += steps
            uses[mode] += checks
            tables[mode] += 1

        for l, word in normal.items():
            block = list(range(l, word.count('T')+1))
            test(block, 'lamp')
            if kind == 'old':
                test(block, 'gate')
        if kind == 'long':
            check_partition(row['long_gate'], values, 3, observed['gate'])
            for block in row['long_gate']:
                test(block, 'gate')
        for edge in row['edges']:
            l, h, challenge = edge['left'], edge['end'], edge['test']
            assert h == extra[l][1].count('T')
            assert edge['gate_pair'] is False
            assert not any((s >> l) & 1 for s in observed['gate'][h])
            test([l]+list(range(l+2, h+1)), 'lamp')
            assert challenge == sorted(set([l-2, l-1, l, l+1, l+2, h]) & set(values))
            for mode in ('lamp', 'gate'):
                groups = edge[mode]
                check_partition(groups, challenge, 3, observed[mode])
                matrix, _, cost = exact_partitions(challenge, observed[mode])
                totals['back'] += cost
                assert len(groups) == matrix[-1][3]
                assert edge[mode+'_needed'] == next(c-1 for c in range(1,len(challenge)+1)
                                                       if matrix[-1][c] <= len(groups))
                for block in groups:
                    test(block, mode)
            totals['edges'] += 1
            totals['edge_saving'] += len(edge['lamp']) < len(edge['gate'])
        assert half == row['half']
        for mode in ('lamp', 'gate'):
            assert uses[mode] == row['calls'][mode] and tables[mode] == row['tables'][mode]
            totals[mode+'_calls'] += uses[mode]
            totals[mode+'_tables'] += tables[mode]
        totals['half'] += half

        hist, first = Counter(), {}
        if ref['subsets']:
            a, legal, ca = exact_partitions(values, observed['lamp'])
            b, restricted, cb = exact_partitions(values, observed['gate'])
            totals['back'] += ca+cb
            for mask in range(1, 1 << len(values)):
                n = mask.bit_count()
                for k in range(n):
                    cap = k+1
                    ordered = plain_groups(mask, cap, values, legal)
                    gate = plain_groups(mask, cap, values, restricted)
                    assert len(gate) == b[mask][cap]
                    opt = a[mask][cap]
                    hist[k,opt,len(ordered),len(gate)] += 1
                    if opt != len(ordered) and k not in first:
                        members = [v for i, v in enumerate(values) if mask & (1 << i)]
                        first[k] = members, opt, ordered, gate
                    totals['caps'] += 1
                    totals['greedy_loss'] += opt < len(ordered)
                    totals['gate_penalty'] += opt < len(gate)
            totals['subsets'] += (1 << len(values))-1
        assert row['counts'] == [list(k)+[v] for k, v in sorted(hist.items())]
        assert [record[0] for record in row['first']] == sorted(first)
        for k, test_set, opt_set, ordered_set, gate_set in row['first']:
            assert first[k] == (test_set, len(opt_set), ordered_set, gate_set)
            check_partition(opt_set, test_set, k+1, observed['lamp'])
        assert totals['back'] <= 50_000_000
    assert next(records, None) is None and next(lab, None) is None
    assert totals['half'] <= 20_000_000 and totals['front'] <= 50_000_000
    assert totals['caps'] == 1_524_928
    print('probe', dict(totals))


def main():
    for name, digest in HASHES.items():
        p = ROOT / name
        if p.is_symlink() or not p.is_file() or sha256(p.read_bytes()).hexdigest() != digest:
            raise SystemExit("missing or changed file: " + name)
    print("Verified", len(HASHES), "file digests. Recomputing independently.", flush=True)
    check_known()
    check_lamp(*check_stress())
    print("Rechecking unequal lanes and exceptional endpoints.", flush=True)
    check_skew()
    print("Rechecking words, label covers and static advice.", flush=True)
    check_labels()
    print("Rechecking both action interfaces and all capacity choices.", flush=True)
    check_probe()
    print("OK. Prediction failures above are retained observations.")


if __name__ == '__main__':
    main()
