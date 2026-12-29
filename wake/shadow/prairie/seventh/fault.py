"""An unknown unreliable address. The strategy only receives test replies.

In public address order S=0..8 and U=9..79. Every pair is tested with 1 and 2.
All return bits in this file use 1 for failure. O = original group, M = moving.
"""
from collections import Counter
from itertools import combinations
from math import comb, prod
import json

from blind import U, masks, pairs, placement
from noise import distributions

SMALL = U[:8]
START = tuple(combinations(SMALL, 2))


def edge(x, y):
    return (x, y) if x < y else (y, x)


def layout(moved):
    blocks = [SMALL]+[U[i:i+9] for i in range(8, 71, 9)]
    if moved:
        blocks[0] += blocks[1][:1]
        blocks[1] = blocks[1][1:]
    return blocks


def move_needed(flag, hits):
    return flag and any(y in SMALL for x, y in hits)  # edges are ascending


def rest(blocks):
    for block in blocks:
        for x, y in combinations(block, 2):
            if y not in SMALL:
                yield x, y


def other_block(blocks, x):
    return min((b for b in blocks if x not in b), key=len)


def follow(blocks, hits, ask):
    """After all 280 base tests, ask at most size(other block) + one more pair."""
    if not hits:
        return 'M'
    common = set(hits[0])
    for pair in hits[1:]:
        common.intersection_update(pair)
    if not common:
        return 'O'
    if len(hits) > 2:
        return 'M'
    if len(hits) == 1:
        a, b = hits[0]
        block = other_block(blocks, a)
        for i, v in enumerate(block):
            if ask(edge(a, v)):
                if ask(edge(b, v)):
                    return 'O'
                for w in block[i+1:]:
                    if ask(edge(b, w)):
                        return 'O'
                return 'M'
        return 'M'
    c, = common
    leaves = sorted(set(hits[0]+hits[1])-{c})
    block = other_block(blocks, c)
    candidate = block[-1]
    for v in block[:-1]:
        if ask(edge(c, v)):
            candidate = v
            break
    for leaf in leaves:
        if ask(edge(leaf, candidate)):
            return 'O'
    return 'M'


def diagnose(ask, flag=True):
    """Run the strategy. ask((u,v)) must test (1,2,u,v), returning 1 for failure."""
    hits = [p for p in START if ask(p)]
    blocks = layout(move_needed(flag, hits))
    hits.extend(p for p in rest(blocks) if ask(p))
    return follow(blocks, hits, ask)


def fixed():
    sizes = [11]+[10]*6
    counted = Counter()
    n = 0
    for occ in distributions(8, sizes):
        n += 1
        pairs_inside = sum(comb(x, 2) for x in occ)
        counted[pairs_inside] += prod(comb(v, x) for v, x in zip(sizes, occ))
    return dict(configs=n, cases=sum(counted.values()), hist=sorted(counted.items()))


def world(shift, H):
    h = min(set(U)-set(H))
    index = {p: i for i, p in enumerate(placement(h, H))}

    def actual(pair):
        cut = (1, 2, index[pair[0]], index[pair[1]])
        return int(not (list(masks(shift, cut))[-1][0] & 1))

    return actual


def controls():
    out = []
    for shift in (0, 1):
        H = list(range(9, 19))
        z = 9
        actual = world(shift, H)
        alarms, changed = [], []
        schedule = pairs(9)*3
        for i, p in enumerate(schedule):
            truth = actual(p)
            reply = shift if p == (9, 18) else truth
            if truth != reply:
                assert z in p
                changed.append(i)
            if reply:
                alarms.append(i)
        out.append(dict(method='three', shift=shift, H=H, z=z, changed=changed,
                        rounds=len(schedule), alarms=alarms, call='O' if len(alarms)>1 else 'M'))

        H = [9, 10, 11, 12, 13, 14, 15, 16, 23, 24]
        actual = world(shift, H)
        z = 9 if shift else 15
        alarms, changed = [], []
        turns = 0
        for p in pairs(8):
            while len(alarms) < 2:
                truth = actual(p)
                reply = shift if z in p else truth
                if truth != reply:
                    changed.append(turns)
                turns += 1
                if not reply:
                    break
                alarms.append(turns-1)
            if len(alarms) == 2:
                break
        out.append(dict(method='retry', shift=shift, H=H, z=z, changed=changed,
                        rounds=turns, alarms=alarms, call='O' if len(alarms)==2 else 'M'))
    return out


def subsets(items):
    for size in range(len(items)+1):
        yield from combinations(items, size)


def possible_bases(shift, flag, moved):
    """Yield z, representative H, observed base failures, number of completions.

    M is independent of H. For O enumerate only cases with nonempty intersection
    of all failed pairs. Other O cases are certified without any follow-up.
    """
    blocks = layout(moved)
    if shift:
        for z in (None, *U):
            neighbors = [edge(z, v) for block in blocks if z in block for v in block if v != z]
            for hits in subsets(neighbors):
                if move_needed(flag, hits) == moved:
                    yield z, U[:10], hits, 1
        return
    for block in blocks:
        other = other_block(blocks, block[0])
        outside = [b for b in blocks if b not in (block, other)]
        for clean in combinations(block, 2):
            for z in U:
                if z in clean:
                    continue
                options = [(clean,)]
                if z in block:
                    options += [(clean, edge(v, z)) for v in clean]
                extra = [next(v for v in b if v != z) for b in outside]
                weight = prod(len(b)-(z in b) for b in outside)
                for hits in options:
                    if move_needed(flag, hits) != moved:
                        continue
                    for q in other:
                        if q != z:
                            yield z, tuple(sorted((*clean, q, z, *extra))), hits, weight


class NeedReply(Exception):
    pass


def explore_tail(shift, blocks, z, H, hits):
    """Branch only on replies to actual probes touching the bad address."""
    stack = [()]
    while stack:
        branch = stack.pop()
        bits = iter(branch)
        probes = []

        def read(p):
            if z in p:
                value = next(bits, None)
                if value is None:
                    raise NeedReply
            else:
                value = int(not shift and p[0] in H and p[1] in H)
            probes.append((p, value))
            return value

        try:
            answer = follow(blocks, hits, read)
        except NeedReply:
            stack.extend((branch+(0,), branch+(1,)))
        else:
            yield answer, probes


def physical_replay(shift, flag, sample):
    """Independently obtain each true reply by stepping the 80 physical positions."""
    actual = world(shift, sample['H'])
    z = sample['z']
    failures = set(tuple(pair) for pair in sample['hits'])
    seen = []
    changes = []

    def read(p):
        truth = actual(p)
        i = len(seen)
        if i < 280:
            report = int(p in failures)
        else:
            expected, report = sample['probes'][i-280]
            assert tuple(expected) == p
        if truth != report:
            assert z in p
            changes.append(i)
        seen.append(p)
        return report

    assert diagnose(read, flag) == sample['answer']
    assert len(seen) == len(set(seen)) == 280+len(sample['probes'])
    assert failures.issubset(seen[:280])
    return changes


def test_strategy(shift, flag):
    hist, kinds = Counter(), Counter()
    longest, worst = {}, {}
    mistakes = []
    total = bases = completions = wrong = 0
    for moved in range(1+flag):
        blocks = layout(moved)
        assert len(set(START).union(rest(blocks))) == 280
        for z, H, hits, weight in possible_bases(shift, flag, moved):
            bases += 1
            completions += weight
            tag = str(moved)+'/'+str(min(len(hits), 3))
            kinds[tag] += 1
            for answer, probes in explore_tail(shift, blocks, z, H, hits):
                total += 1
                count = 280+len(probes)
                hist[count] += 1
                failed = answer != ('M' if shift else 'O')
                if count > longest.get(tag, 0) or failed:
                    sample = dict(z=z, H=H, hits=hits, probes=probes, answer=answer)
                    if count > longest.get(tag, 0):
                        worst[tag], longest[tag] = sample, count
                    if failed:
                        wrong += 1
                        if len(mistakes) < 10:
                            mistakes.append(sample)
    for sample in [*worst.values(), *mistakes]:
        sample['flips'] = physical_replay(shift, flag, sample)
    return dict(shift=shift, change=flag, bases=bases, expanded_bases=completions,
                traces=total, by_type=sorted(kinds.items()), rounds=sorted(hist.items()),
                errors=wrong, examples=mistakes, longest=worst)


def run():
    rows = [test_strategy(shift, flag) for flag in (False, True) for shift in (0, 1)]
    return dict(fixed=fixed(), controls=controls(), strategies=rows)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True, separators=(',', ':')))
