"""Check single, pair and reuse surveys without loading their generators."""
from collections import Counter
from itertools import combinations_with_replacement, product
from pathlib import Path
import json


def demand(flag, context):
    if not flag:
        raise ValueError(context)


def data(stem):
    return iter(map(json.loads, Path(__file__).with_name(stem+'.jsonl').read_text().splitlines()))


def compare(src, expected):
    observed = next(src, None)
    demand(observed == expected, (observed, expected))


def strings(m):
    words = ['0']
    for _ in range(1, m):
        words = [p + str(k) for p in words for k in range(int(max(p))+2)]
    return words


def records(word):
    return [frozenset(i for i, x in enumerate(word) if x == y) for y in sorted(set(word))]


def code(values):
    return sum(1 << i for i in values)


def grid(n):
    return [''.join(w) for w in product('01', repeat=n)]


def fits(cell, rows, x):
    return all(any(rows[k][j] == bit for k in cell) for j, bit in enumerate(x))


def raw(word, rows):
    cs = records(word)
    return [tuple(c for c in cs if fits(c, rows, x)) for x in rows]


def price(n):
    # A cube is determined by two comparable opposite corners.
    size = 1 << n
    costs = [0] + [size]*((1 << size)-1)
    shapes = {code(i for i in range(size) if i & lo == lo and i | hi == hi)
              for hi in range(size) for lo in range(size) if lo & hi == lo}
    seen = {0}
    front = {0}
    d = 0
    while front:
        d += 1
        front = {state | s for state in front for s in shapes} - seen
        for state in front:
            costs[state] = d
        seen.update(front)
    return costs


def tables(n):
    rows = grid(n)
    for bits in product('01', repeat=len(rows)):
        table = ''.join(bits)
        action = records(table)
        direct = [set().union(*(a for a in action if fits(a, rows, x))) for x in rows]
        yield table, direct


def single_check(src, n):
    rows = grid(n)
    size = len(rows)
    variants = [(s, raw(s, rows)) for s in strings(size) if max(s) <= '3']
    costs = price(n)
    total = 0
    for t, direct in tables(n):
        side = {y: {i for i, bit in enumerate(t) if bit == y} for y in '01'}
        depends = sum(any(t[i] != t[i ^ (1 << j)] for i in range(size)) for j in range(n))
        prices = sum(costs[code(a)] for a in side.values())
        un = [i for i in range(size) if direct[i] != side[t[i]]]
        answer = dict(n=n, table=t, depends=depends, direct_unknown=len(un),
                      boxes=prices, by_size=[])
        for k in range(1, 5):
            first = amb = None
            count = passed = uncertain = mixed = 0
            for name, guesses in variants:
                if int(max(name))+1 != k:
                    continue
                count += 1
                # A wrong response survives iff it has support both from
                # the clamped inputs and from a feasible value of this slot.
                undecided = sum(any(not a <= side[t[i]] for a in guesses[i]) for i in un)
                uncertain += undecided
                if undecided:
                    continue
                passed += 1
                first = first or name
                if any(sum(not a.isdisjoint(side[t[i]]) for a in g) > 1
                       for i, g in enumerate(guesses)):
                    mixed += 1
                    if not amb:
                        amb = [name, [code(i for i, g in enumerate(guesses)
                                           if a in g and not a.isdisjoint(side[t[i]]))
                                      for a in records(name)]]
            total += count
            answer['by_size'].append(dict(total=count, correct=passed, partial=count-passed,
                                          errors=0, wrong_rows=0, undecided_rows=uncertain,
                                          schedule_diff=0, ambiguous_on_success=mixed,
                                          first=first, ambiguous=amb, bad=None))
            demand(bool(passed) == (depends < 2 or prices <= k), (t, k))
        compare(src, answer)
    return total


def features(n):
    rows = grid(n)
    size = len(rows)
    parity = [i.bit_count() % 2 for i in range(size)]
    groups = {}
    for name in strings(size):
        if max(name) == '0':
            continue
        active = [code(set().union(*g)) for g in raw(name, rows)]
        cells = records(name)
        lookup = [code(cells[int(ch)]) for ch in name]
        private = code(i for i in range(size) if lookup[i] == 1 << i)
        homogeneous = code(i for i in range(size)
                           if all(parity[j] == parity[i] for j in cells[int(name[i])]))
        groups.setdefault(len(cells), []).append((name, active, private, homogeneous, lookup))
    return groups


def expand(lookup, size):
    out = [0]
    for i in range(size):
        out.extend([v | lookup[i] for v in out])
    return out


def pairs_check(src, n, candidates):
    size = 1 << n
    all_bits = (1 << (1 << size))-1
    # Column support of the true response is guaranteed. For the opposite
    # response a single row with a different label is sufficient.
    acts = list(tables(n))
    direct = [code(j for j, (t, d) in enumerate(acts)
                   if all(t[r] == t[i] for r in d[i])) for i in range(size)]
    mono = [code(j for j, (t, _) in enumerate(acts)
                 if len({t[r] for r in range(size) if s >> r & 1}) == 1)
            for s in range(1 << size)]
    def verdict(opts):
        answer = all_bits
        for d, can in zip(direct, opts):
            answer &= d | can
        return answer
    cs = []
    for name, a, _, _, row in candidates:
        grow = expand(row, size)
        opts = [mono[x] for x in a]
        useless = all_bits
        for d, can in zip(direct, opts):
            useless &= d | ~can
        cs.append((name, a, [mono[x] for x in grow], opts, verdict(opts), useless))
    names = ['full', 'cut', 'needs_link', 'needs_both', 'silent_link']
    freq = [Counter() for _ in acts]
    first = [{} for _ in acts]
    total = 0
    for (w, a, left, ax, va, ua), (z, b, right, bx, vb, ub) in combinations_with_replacement(cs, 2):
        total += 1
        # Surviving cells on either side must contain at least one row of
        # the common set. They need not contain the same wrong-label row.
        common = [s & t for s, t in zip(a, b)]
        good = verdict(left[u] | right[u] for u in common)
        cut = verdict(u | v for u, v in zip(ax, bx))
        demand(cut & ~good == 0, (w, z))
        for key, yes in zip(names, [good, cut, good ^ cut, good & ~(va | vb),
                                     good & ua & ub & ~cut]):
            while yes:
                i = yes.bit_length()-1
                freq[i][key] += 1
                first[i].setdefault(key, [w, z])
                yes ^= 1 << i
    for i in sorted(range(len(acts)), key=lambda i: int(acts[i][0][::-1], 2)):
        compare(src, dict(n=n, table=acts[i][0], total=total,
                          first=first[i], **{k: freq[i][k] for k in names}))
    return total


def reuse_check(src, n, groups):
    size = 1 << n
    u = (1 << size)-1
    other = [code(z for z in range(size) if (i ^ z).bit_count() % 2) for i in range(size)]
    total = 0
    for q, r in combinations_with_replacement(range(2, size+1), 2):
        first = {}
        hist = [0]*(size+1)
        private = parity = 0
        for j, (s, a, pa, ha, _) in enumerate(groups[q]):
            for t, b, pb, hb, _ in groups[r][j if q == r else 0:]:
                owners = pa | pb
                private += owners == u
                # Any non-unique record in the common set prevents
                # identification. For parity, a mixed cell on BOTH sides
                # prevents an answer. Each record has its own true pair.
                solved = 0
                odd = True
                for i, (x, y) in enumerate(zip(a, b)):
                    shared = x & y
                    if owners >> i & 1 and shared.bit_count() == 1:
                        solved += 1
                    if shared & other[i] or (shared & ~ha and shared & ~hb):
                        odd = False
                hist[solved] += 1
                parity += odd
                demand((solved == size) == (owners == u), (s, t))
                if solved == size:
                    first.setdefault('universal', [s, t])
                elif odd:
                    first.setdefault('parity_fail', [s, t])
        demand(bool(hist[-1]) == (q+r >= size+2), (q, r))
        compare(src, dict(n=n, q=q, r=r, pairs=sum(hist), identified=hist,
                          private=private, parity=parity, universal=hist[-1], first=first))
        total += sum(hist)
    return total


def early():
    one, two, frozen = map(data, ['single', 'pair', 'reuse'])
    for n in (2, 3):
        groups = features(n)
        print(n, 'single', single_check(one, n), 'pairs', pairs_check(two, n, groups[3]),
              'frozen', reuse_check(frozen, n, groups), flush=True)
    for n in range(2, 8):
        m = 1 << n
        for mode in ['all', 'tree', 'none']:
            isolated = mode == 'none' and n > 2
            compare(frozen, dict(n=n, mode=mode, removed='', slots=m-2,
                                 identified=0 if isolated else m,
                                 rounds=1 if isolated else n-1))
        for k in range(1, n):
            for bits in grid(k):
                compare(frozen, dict(n=n, mode='all', removed=bits, slots=m-3,
                                     identified=m-(m >> k), rounds=n-1))
    for it in [one, two, frozen]:
        demand(next(it, None) is None, 'extra data')


if __name__ == '__main__':
    early()
