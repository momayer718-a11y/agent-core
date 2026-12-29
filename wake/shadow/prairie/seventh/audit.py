"""Independent checks of the counts and witnesses. Uses only supplied tables.

This file does not import any of the four experiment modules. All functions
return values in memory and leave the input objects untouched.
"""
from collections import Counter, defaultdict
from functools import cache
from itertools import combinations, product
from math import comb


def step_table(shift):
    # Incoming edges per terminal, without any formula for entire active groups.
    incoming = []
    for p in range(80):
        g, j = divmod(p, 10)
        incoming.append(tuple(sum(1 << (10*src+i) for i in range(10) if i != j)
                              for src in ((g-shift) % 8, (g-shift-1) % 8)))

    def advance(x):
        return sum(1 << p for p, (a, b) in enumerate(incoming)
                   if (x & a).bit_count() >= 8 or (x & b).bit_count() >= 8)

    update = cache(advance)
    initial = (1 << 9)-1
    start = update(initial)
    active = [i for i in range(80) if (start >> i) & 1]
    assert len(active) == 20
    known_idle = 9-len(set(active) & set(range(9)))
    table = {}
    totals = [[0, 0] for _ in range(5)]
    for k in range(5):
        for stops in combinations(active, k):
            mask = sum(1 << p for p in stops)
            value = start ^ mask
            trace = '1'+str(value & 1)
            for _ in range(15):
                value = update(value)
                trace += str(value & 1)
            table[mask] = trace
            assert value in (0, (1 << 80)-1)
            a = (mask >> (10*shift) & 1023).bit_count()
            b = (mask >> (10*shift+10) & 1023).bit_count()
            assert (value == 0) == (a == b == 2)
            for j in range(5-k):
                ways = comb(known_idle, j)*comb(60-known_idle, 4-k-j)
                known = j+(mask & initial).bit_count()
                if ways:
                    totals[known][int(not value)] += ways
    return start, table, totals


def bit_path(tables, shift, physical):
    active, table, _ = tables[shift]
    return table[active & sum(1 << p for p in physical)]


def actual(tables, shift, group1, hole):
    assert len(group1) == len(set(group1)) == 10
    rest = sorted(set(range(9, 80))-set(group1)-{hole})
    labels = [*range(9), hole, *sorted(group1), *rest]
    assert sorted(labels) == list(range(80))
    location = {p: i for i, p in enumerate(labels)}

    def read(edge):
        x, y = edge
        bits = bit_path(tables, shift, [1, 2, location[x], location[y]])
        return int(bits[-1] == '0')
    return read


def list_pairs(blocks):
    return [(a, b) for i in range(blocks)
            for a in range(9+i, 80, blocks) for b in range(a+blocks, 80, blocks)]


def check_initial(data, tables):
    for shift, row in enumerate(data['worlds']):
        assert len(tables[shift][1]) == sum(comb(20, i) for i in range(5))
        assert row['delivered_failed_by_number_known'] == tables[shift][2]
        assert sum(x+y for x, y in tables[shift][2]) == comb(80, 4)
        assert row['no_cut_x'] == bit_path(tables, shift, ())
        assert row['no_cut_x'] == ('1000'+'1'*13 if shift else '1'*17)
        assert len(row['rows']) == 22
        for item in row['rows']:
            assert item['x'] == bit_path(tables, shift, item['first'])
        assert row['errors'] == {'inside': {'fp': comb(20, 4)-2025, 'fn': 0},
                                 'split': {'fp': 0, 'fn': 0}}
    schedule = list_pairs(9)
    assert len(schedule) == len(data['removals']) == 245
    for pair, sample in zip(schedule, data['removals']):
        assert list(pair) == sample['removed']
        for shift in range(2):
            read = actual(tables, shift, sample['group1'], sample['hole'])
            hits = [list(p) for p in schedule if read(p)]
            assert hits == sample['hits'][shift] == ([] if shift else [list(pair)])


def histogram(sizes, chosen):
    # Product of bivariate polynomials in the chosen vertices and the covered pairs.
    poly = {(0, 0): 1}
    configs = [1]+[0]*chosen
    for k in sizes:
        step = Counter()
        for (a, b), coeff in poly.items():
            for t in range(min(k, chosen-a)+1):
                step[a+t, b+comb(t, 2)] += coeff*comb(k, t)
        poly = step
        configs = [sum(configs[max(0, i-k):i+1]) for i in range(chosen+1)]
    return configs[-1], sorted([b, v] for (a, b), v in poly.items() if a == chosen)


def even(n, r):
    return sum(comb((n+i)//r, 2) for i in range(r))


def check_coverage(record, tables):
    for d, row in enumerate(record['coverage'], 1):
        r = 10-d
        assert row['d'] == d and row['cost'] == even(71, r)
        assert row['sizes'] == sorted(((71+i)//r for i in range(r)), reverse=True)
        assert histogram(row['sizes'], 10) == (row['config_count'], row['hist'])
        assert row['group_count'] == comb(71, 10) and row['hist'][0][0] == d
        assert row['ten_to_seventy_one'] == [even(n, r) for n in range(10, 72)]
        assert row['slack'] == 69*even(71, r)-71*even(70, r)
        assert 0 <= row['slack'] < 66
        for shift in range(2):
            read = actual(tables, shift, row['H'], row['h'])
            hits = [i for i, pair in enumerate(list_pairs(r)) if read(pair)]
            assert hits == row['hits'][shift] and len(hits) == (0 if shift else d)
    for row in record['fixed']:
        e, s = row['e'], row['s']
        d = 2*e+s+1
        for extra, item in zip((-1, 0, 1, 0), [*row['boundaries'], row['full_repetition']]):
            n = item['length']
            count = sum(comb(n, j)*comb(n-j, i) for j in range(s+1) for i in range(e+1))
            common = comb(d-1, s)*comb(2*e, e) if extra < 0 else 0
            assert item['intersection'] == common and item['distance'] == d+extra
            assert item['O'] == [count, common] and item['M'] == [count, 0]
        assert row['full_repetition']['length'] == 245*d
        assert [x['length'] for x in row['boundaries']] == [
            even(71, 10-d)+i for i in (-1, 0, 1)]


def atomic(n, e, cap, original):
    """Count one reply per transition. Insert erasures analytically afterward."""
    bits = (0, 1) if original else (0,)
    # Current item number, truth, second read, true positives to date, lies, alerts.
    states = {(1, b, False, b, 0, 0): 1 for b in bits}
    finished = Counter()
    turns = 0
    while states:
        turns += 1
        dest = defaultdict(int)
        for (i, b, repeat, positives, spent, seen), count in states.items():
            for answer in (0, 1):
                f = spent+int(b != answer)
                if f > e:
                    continue
                hit = seen+answer
                if hit <= e and answer and not (repeat and cap):
                    dest[i, b, True, positives, f, hit] += count
                elif hit > e or i == n:
                    suffixes = 1
                    if original:
                        suffixes = (1 << (n-i))-sum(comb(n-i, j)
                                                    for j in range(e+1-positives))
                    if suffixes:
                        finished[turns, int((hit > e) != original)] += count*suffixes
                else:
                    for nxt in bits:
                        dest[i+1, nxt, False, min(positives+nxt, e+1), f, hit] += count
        states = dest
    return finished


def check_atomic(record):
    solved = cache(atomic)
    short = full = 0
    for row in record['adaptive']:
        n, e, s = row['base'], row['e'], row['s']
        assert n == even(71, 9-e)
        for method, kind in product(('cap', 'repeat'), ('O', 'M')):
            table = solved(n, e, method == 'cap', kind == 'O')
            # j erasures can be distributed before t replies in C(t+j-1,j) ways.
            counts = [sum(amount*comb(t+s, s) for (t, wrong), amount in table.items()
                          if wrong == flag) for flag in (0, 1)]
            ref = row[method][kind]
            assert counts == [ref['correct'], ref['errors']]
            assert max(t for t, wrong in table)+s == ref['longest'] == n+e+s
            assert bool(counts[1]) == (kind == 'O' and method == 'cap' and e >= 2)
            assert (row[method][kind+'_run']['call'] != kind) == bool(counts[1])
            full += 1
            # Fully materialize all eligible six-item strings, including their suffixes.
            brute = Counter()
            for word in product((0, 1), repeat=6):
                if (kind == 'M' and any(word)) or (kind == 'O' and sum(word) <= e):
                    continue
                stack = [(0, 0, 0, 0, 0, False)]
                while stack:
                    i, seen, cost, f, g, second = stack.pop()
                    if i == 6 or seen > e:
                        brute[cost, int((seen > e) != (kind == 'O'))] += 1
                        continue
                    if g < s:
                        stack.append((i, seen, cost+1, f, g+1, second))
                    for bit in (0, 1):
                        nf = f+(bit != word[i])
                        again = bit and not (method == 'cap' and second)
                        if nf <= e:
                            stack.append((i+(not again), seen+bit, cost+1, nf, g, again))
            expected = Counter()
            for (t, wrong), amount in solved(6, e, method == 'cap', kind == 'O').items():
                for j in range(s+1):
                    expected[t+j, wrong] += comb(t+j-1, j)*amount
            assert expected == brute
            short += 1
    return short, full


def check_stars(row):
    """Closed counts for failures sharing one endpoint, without visiting a tree."""
    moved_ok, moving = row['change'], row['shift']
    length, base = Counter(), Counter()
    weighted = 0
    if moving:
        length[280] = base['0/0'] = 72
    # Number of blocks, size P, size Q, eligible initial endpoints and moved flag.
    types = [(7, 9, 8, 9, '0/')]
    types += [(1, 9, 8, 8, '1/')] if moved_ok else [(1, 8, 9, 8, '0/')]
    for copies, p, m, centers, label in types:
        single = copies*comb(centers, 2)
        double = copies*centers*comb(p-1, 2)
        bigger = copies*centers*(2**(p-1)-p-comb(p-1, 2))
        if moving:
            base[label+'1'] += 2*single
            base[label+'2'] += double
            base[label+'3'] += bigger
            length[280] += bigger
            length[280+m] += 2*single
            length[281+m] += m*single
            for i in range(1, m+1):
                length[282+min(i, m-1)] += double
        else:
            base[label+'1'] += 68*m*single
            base[label+'2'] += 2*m*double
            weighted += (62*single+2*double)*m*9**6
            for i in range(1, m+1):
                # A single observed edge. The faulty contact can precede the good
                # one, causing a false lead. At each length the total is constant.
                length[281+i] += (67+m)*single
                j = min(i, m-1)
                length[281+j] += 2*double
                length[282+j] += double
    assert dict(row['rounds']) == length and dict(row['by_type']) == base
    assert row['traces'] == sum(length.values()) and row['bases'] == sum(base.values())
    assert row['expanded_bases'] == (row['bases'] if moving else weighted)
    assert max(length) == 290-int(moved_ok) and row['errors'] == 0
    assert not row['examples']


def check_examples(record, tables):
    table = record['fixed']
    assert histogram([11]+[10]*6, 8) == (table['configs'], table['hist'])
    assert table['cases'] == comb(71, 8) and table['hist'][0][0] == 1
    total = 0
    for row in record['strategies']:
        check_stars(row)
        for tag, example in row['longest'].items():
            hits = {tuple(p) for p in example['hits']}
            moved = row['change'] and any(max(p) < 17 for p in hits)
            assert tag == str(int(moved))+'/'+str(min(len(hits), 3))
            cuts = [9, 17+int(moved), *range(26, 81, 9)]
            groups = [tuple(range(a, b)) for a, b in zip(cuts, cuts[1:])]
            base = [p for group in groups for p in combinations(group, 2)]
            ordered = sorted(base, key=lambda p: (max(p) >= 17, *p))
            assert len(ordered) == 280 and hits.issubset(ordered)
            asked = [(p, int(p in hits)) for p in ordered]+example['probes']
            H = example['H']
            read = actual(tables, row['shift'], H, min(set(range(9, 80))-set(H)))
            changes = [i for i, (p, value) in enumerate(asked) if read(p) != value]
            assert changes == example['flips'] and all(example['z'] in asked[i][0] for i in changes)
            assert example['answer'] == ('M' if row['shift'] else 'O')
            total += 1
    return total


def cost_bounds(data):
    # Independent integer partitions and a lower bound obtained by equalizing
    # all augmented sizes, without iterating partitions.
    for label, n, r in (('main', 71, 8), ('miniature_bound', 7, 3)):
        m = n-r-1
        count = [1]+[0]*m
        for line in data[label]['profiles']:
            k = line['blocks']
            for t in range(k, m+1):
                count[t] += count[t-k]
            assert count[m-k] == line['count']
            for p in range(3):
                add = max(0, k+1+p-r)
                sizes = line['examples'][p]
                assert sum(sizes) == m and len(sizes) == k and min(sizes) > 0
                val = 1+sum(comb(v+1, 2) for v in sizes)+sum(sorted(sizes)[:add])
                assert val == line['minimum'][p] == 1+even(m+k+add, k)-add
        assert data[label]['minimum'] == [even(n+p, r)-p for p in range(3)]


def miniature(table):
    """Independently characterize the small graphs using 3 outside neighborhoods.

    Bit i of links indicates adjacency of the two outside vertices other than i.
    For every legal marking, test both directed copies of every outside edge.
    """
    legal = {}
    freq = Counter()
    mins = [99]*3
    clones = 0
    for neighbors in product(range(16), repeat=3):
        for links in range(8):
            outside_sets = [(0,), (1,), (2,)]
            outside_sets += [(i, j) for i, j in combinations(range(3), 2)
                             if not links & (1 << (3-i-j))]
            if not links:
                outside_sets.append((0, 1, 2))
            valid = True
            for group in outside_sets:
                free = 15
                for v in group:
                    free &= ~neighbors[v]
                take = free.bit_count()-int(free & 3 == 3)
                if take+len(group) > 3:
                    valid = False
                    break
            if not valid:
                continue
            must = []
            for mark in range(8):
                forced = 12
                for group in outside_sets:
                    if len(group) > 2 or any(mark & (1 << v) or neighbors[v] & 3 for v in group):
                        continue
                    if len(group) == 2:
                        forced = 0
                    else:
                        linked = neighbors[group[0]] & 12
                        # A sole neighbor is replaced. Its non-neighbor remains.
                        if linked != 12:
                            forced &= {0: 0, 4: 8, 8: 4}[linked]
                # Check labels, not only cardinality, against all potential pairs.
                pool = [2, 3]+[4+i for i in range(3)
                               if not ((mark >> i) & 1 or neighbors[i] & 3)]
                direct = 12
                for a, b in combinations(pool, 2):
                    if a < 4 and b >= 4 and (neighbors[b-4] >> a) & 1:
                        continue
                    if a >= 4 and links & (1 << (11-a-b)):
                        continue
                    direct &= (1 << a) | (1 << b)
                assert forced == direct
                must.append(forced)
                num = forced.bit_count()
                freq[num] += 1
                cost = 1+sum(x.bit_count() for x in neighbors)+links.bit_count()+mark.bit_count()
                for p in range(num+1):
                    mins[p] = min(mins[p], cost)
            legal[neighbors, links] = must
    for (neighbors, links), before in legal.items():
        for x, y in product(range(3), repeat=2):
            if x == y or not (links >> (3-x-y) & 1):
                continue
            changed = list(neighbors)
            changed[y] = neighbors[x]
            new_links = (links & ~(1 << x)) | ((links >> y & 1) << x)
            after = legal[tuple(changed), new_links]
            for mark, required in enumerate(before):
                new_mark = (mark & ~(1 << y)) | ((mark >> x & 1) << y)
                assert required & ~after[new_mark] == 0
                clones += 1
    assert table['checked'] == 2**18 and table['valid'] == 8*len(legal)
    assert table['minimum'] == mins and dict(table['by_mandatory']) == freq
    assert table['violations'] == []
    return clones


def check(blind, noise, fault, bound):
    tables = [step_table(i) for i in range(2)]
    check_initial(blind, tables)
    check_coverage(noise, tables)
    short, full = check_atomic(noise)
    samples = check_examples(fault, tables)
    cost_bounds(bound)
    copies = miniature(bound['miniature'])
    return dict(damage_masks=sum(len(table) for _, table, _ in tables),
                short_automata=short, full_automata=full, slow_examples=samples,
                star_traces=sum(r['traces'] for r in fault['strategies']), clone_checks=copies)
