"""Repeated blind tests with adversarial substitutions and visible erasures.

Inside this module 1 denotes a reported failure, 0 a delivery, '-' a missing reply.
"""
from collections import Counter
from itertools import product
from math import comb, prod
import json

from blind import U, masks, pairs, piles, placement


def balanced(n, r):
    q, b = divmod(n, r)
    return r*comb(q, 2) + b*q


def distributions(left, sizes, prefix=()):
    if len(sizes) == 1:
        if left <= sizes[0]:
            yield prefix+(left,)
        return
    for x in range(min(sizes[0], left)+1):
        yield from distributions(left-x, sizes[1:], prefix+(x,))


def coverage(d):
    r = 10-d
    blocks = piles(r)
    sizes = list(map(len, blocks))
    per_weight = Counter()
    cases = 0
    witness, best = None, 46
    for config in distributions(10, sizes):
        cases += 1
        ways = prod(comb(n, x) for n, x in zip(sizes, config))
        hits = sum(comb(x, 2) for x in config)
        per_weight[hits] += ways
        if hits < best:
            best = hits
            witness = sorted(p for block, k in zip(blocks, config) for p in block[:k])
    assert sum(per_weight.values()) == comb(len(U), 10)
    # Delete each vertex once. Each edge remains in n-2 of the n smaller graphs.
    lower = [d]
    for n in range(11, 72):
        lower.append((n*lower[-1]+n-3)//(n-2))
    cost = len(pairs(r))
    h = min(set(U)-set(witness))
    lookup = {addr: pos for pos, addr in enumerate(placement(h, witness))}
    physical = [[], []]
    for i, (x, y) in enumerate(pairs(r)):
        cut = (1, 2, lookup[x], lookup[y])
        for shift in (0, 1):
            if not list(masks(shift, cut))[-1][0] & 1:
                physical[shift].append(i)
    return dict(d=d, cost=cost, sizes=sizes, config_count=cases,
                group_count=sum(per_weight.values()), hist=sorted(per_weight.items()),
                ten_to_seventy_one=lower, slack=69*cost-71*lower[-2],
                h=h, H=witness, hits=physical)


def fixed_counts(length, distance, e, s):
    """Count full-length noisy words by the numbers of erased and flipped positions."""
    # Truth is all 0 in M. In O it has exactly 'distance' ones.
    def one_side(w, is_O):
        legal, errors = 0, 0
        for er_pos in range(min(w, s)+1):
            for er_neg in range(min(length-w, s-er_pos)+1):
                for flip_pos in range(min(w-er_pos, e)+1):
                    for flip_neg in range(min(length-w-er_neg, e-flip_pos)+1):
                        k = (comb(w, er_pos)*comb(length-w, er_neg) *
                             comb(w-er_pos, flip_pos)*comb(length-w-er_neg, flip_neg))
                        legal += k
                        if (w-er_pos-flip_pos+flip_neg > e) != is_O:
                            errors += k
        return legal, errors

    # The common words on the agreeing positions are counted by multiplicity.
    common = 0
    first = None
    for pattern in product('01-', repeat=distance):
        gaps = pattern.count('-')
        worst = max(pattern.count('1'), pattern.count('0'))
        if gaps > s or worst > e:
            continue
        first = first or (''.join(pattern), length-distance)
        same = length-distance
        for more in range(min(s-gaps, same)+1):
            for extra in range(min(e-worst, same-more)+1):
                common += comb(same, more)*comb(same-more, extra)
    return dict(length=length, distance=distance, O=one_side(distance, True),
                M=one_side(0, False), intersection=common, sample=first)


def fixed_grid(e, s, rows):
    d = 2*e+s+1
    n = rows[d-1]['cost']
    return dict(e=e, s=s, d=d,
                boundaries=[fixed_counts(n+i, d+i, e, s) for i in (-1, 0, 1)],
                full_repetition=fixed_counts(d*rows[0]['cost'], d, e, s))


def local_paths(bit, alarm, e, s, capped):
    """One base item, including every retry. Stop once the answer is determined."""
    stack = [(alarm, 0, 0, False, 0)]
    while stack:
        seen, flips, gaps, second, length = stack.pop()
        if gaps < s:
            stack.append((seen, flips, gaps+1, second, length+1))
        for reply in (0, 1):
            used = flips+(reply != bit)
            if used > e:
                continue
            total = seen+reply
            if not reply or total > e or (capped and second):
                yield total, used, gaps, length+1
            else:
                stack.append((total, used, gaps, True, length+1))


def automaton(length, e, s, capped, is_O):
    """Count pairs of complete binary base words and stopped noisy transcripts.

    Prefix-equivalent paths retain their count and the maximum length to that state.
    If O stops early, all legal completions of its base word are counted.
    """
    memo = {}
    words = 2**length-sum(comb(length, j) for j in range(e+1)) if is_O else 1
    states = {(0, 0, 0, 0): (1, 0)}
    correct = errors = longest = visited = 0
    for i in range(length):
        remaining = length-i-1
        dst = {}
        visited += len(states)
        for (marked, alarm, used, lost), (count, depth) in states.items():
            for bit in ((0, 1) if is_O else (0,)):
                have = min(e+1, marked+bit)
                if is_O and have+remaining <= e:
                    continue
                key = bit, alarm, used, lost
                if key not in memo:
                    memo[key] = tuple(local_paths(bit, alarm, e, s, capped))
                for total, f, g, extra in memo[key]:
                    cost = depth+extra
                    if used+f > e or lost+g > s:
                        continue
                    if total > e or remaining == 0:
                        options = 1
                        if is_O:
                            options = 2**remaining-sum(comb(remaining, j)
                                                       for j in range(e+1-have))
                        longest = max(longest, cost)
                        if (total > e) == is_O:
                            correct += options*count
                        else:
                            errors += options*count
                    else:
                        nxt = have, total, used+f, lost+g
                        cnt, prev = dst.get(nxt, (0, 0))
                        dst[nxt] = cnt+count, max(prev, cost)
        states = dst
    assert not states
    return dict(words=words, correct=correct, errors=errors, longest=longest, states=visited)


def replay(length, hits, e, s, capped, flipped, missing):
    """The two budgets apply to actual calls, indexed from zero, even on a retry."""
    turns = seen = 0
    events = []
    for i in range(length):
        second = False
        while True:
            actual = int(i in hits)
            result = '-' if turns in missing else str(actual ^ (turns in flipped))
            if actual or result != '0':
                events.append((turns, i, actual, result))
            turns += 1
            if result == '-':
                continue
            if result == '0':
                break
            seen += 1
            if seen > e:
                return dict(call='O', turns=turns, events=events)
            if capped and second:
                break
            second = True
    return dict(call='M', turns=turns, events=events)


def adaptive_grid(e, s, rows):
    item = rows[e]
    n = item['cost']
    original, moving = item['hits']
    # Hide e genuine hits in O. In M inject e false failures at the start.
    missing = set(range(s))
    erased_O = {s+i for i in original[:e]}
    fake_M = set(range(s, s+e))
    out = dict(e=e, s=s, base=n)
    for label, cap in (('repeat', False), ('cap', True)):
        out[label] = dict(O=automaton(n, e, s, cap, True), M=automaton(n, e, s, cap, False),
                          O_run=replay(n, original, e, s, cap, erased_O, missing),
                          M_run=replay(n, moving, e, s, cap, fake_M, missing))
    return out


def run():
    rows = [coverage(d) for d in range(1, 6)]
    fixed = [fixed_grid(e, s, rows) for e in range(3) for s in range(5-2*e)]
    adaptive = [adaptive_grid(e, s, rows) for e in range(5) for s in range(5-e)]
    return dict(coverage=rows, fixed=fixed, adaptive=adaptive)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True, separators=(',', ':')))
