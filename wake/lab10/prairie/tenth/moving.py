"""Two independent descriptions of full-capacity operation.
Internally bit zero is the earliest position. No tape index is a gate input.
"""
from collections import defaultdict
from functools import lru_cache
from itertools import product
from math import lcm
from hook import write


def low(value):
    return (value & -value).bit_length()-1


def block(n, tape, order, limit):
    # Process whole physical jams, including intervening successful carts.
    pos = now = errors = 0
    full = (1 << n)-1
    while order != tape:
        diff = tape ^ order
        ahead = ((diff | (diff << n)) >> pos) & full
        offset = low(ahead)
        now += offset
        if now >= limit:
            break
        i = (pos+offset) % n
        # Beginning with direction x, find the first opposite direction.
        different = order ^ (full if order & (1 << i) else 0)
        gap = low((different | (different << n)) >> i)
        if not gap or now+gap >= limit:
            raise RuntimeError(('jam across horizon', n, tape, order, now, gap))
        j = (i+gap) % n
        errors |= (((diff | (diff << n)) >> i) & ((1 << (gap+1))-1)) << now
        order ^= (1 << i) | (1 << j)
        pos = (j+1) % n
        now += gap+1
    return errors, tape ^ order


def pulse(n, gaps, pending, limit):
    # A pulse waits until the next occurrence of its own desired letter.
    # Another loss strictly inside that interval annihilates both.
    errors = 0
    while pending:
        t = low(pending)
        if t >= limit:
            break
        flag = 1 << t
        pending -= flag
        errors |= flag
        end = t+gaps[t % n]
        if pending and low(pending) < end:
            flag = pending & -pending
            pending -= flag
            errors |= flag
        else:
            flag = 1 << (end+n)
            if pending & flag:
                raise AssertionError('two predictions for one position')
            pending |= flag
    return errors, pending >> limit


def info(tape, n):
    letters = [(tape >> i) & 1 for i in range(n)]
    gap = [next(k for k in range(1, n+1) if letters[(i+k) % n] == bit)
           for i, bit in enumerate(letters)]
    heights = [0]
    ranks, counts, base = [], [0, 0], [[], []]
    for i, bit in enumerate(letters):
        ranks.append(counts[bit])
        base[bit].append(counts[1-bit]-counts[bit])
        counts[bit] += 1
        heights.append(counts[1]-counts[0])
    width = max(heights)-min(heights)
    pairs = []
    for i, x in enumerate(letters):
        for j in range(i+1, n):
            if letters[j] == x:
                continue
            rank_delta = ranks[j]-ranks[i]
            stays = counts[0] == counts[1] and (
                1+max(base[x]) <= rank_delta <= counts[x]-1+min(base[x]))
            pairs.append(((1 << i) | (1 << j), stays))
    return gap, width, pairs


@lru_cache(None)
def balanced_masks(n, count):
    return tuple(i for i in range(1, (1 << n)-1) if i.bit_count() == count)


GROUPS = ('n,ones,width,scope,tapes,vulnerable,starts,wrong_forever,'
          'pairs,pair_survive,max_pairs_left,max_clean_from,max_horizon')
WORDS = 'n,tape,ones,width,pairs,survive,first_survivor'


def sweep(max_n=14):
    totals = defaultdict(lambda: [0]*6+[-1, 0, 0])
    details = []
    tested = 0
    for n in range(3, max_n+1):
        for t in range(1, (1 << n)-1):
            ones = t.bit_count()
            half = 2*ones == n
            limit = n*lcm(ones+1, n-ones+1)
            if limit > 100000:
                raise RuntimeError(('cutoff', n, t))
            gaps, width, pairs = info(t, n)
            key = (n, ones, width if half else 0, 'all' if n <= 11 else 'pair')
            total = totals[key]
            target = dict(pairs)
            masks = ((t ^ w for w in balanced_masks(n, ones)) if n <= 11 else target)
            pair_losses = bad = 0
            first = ''
            for initial in masks:
                tested += 1
                if tested > 5000000:
                    raise RuntimeError('denominator limit')
                a, survivors = block(n, t, initial ^ t, limit)
                b, rest = pulse(n, gaps, initial, limit)
                if a != b or rest != survivors:
                    raise AssertionError(('trace', n, t, initial, a, b, survivors, rest))
                if rest and not half:
                    raise AssertionError(('unbalanced', n, t, initial))
                if initial in target:
                    if bool(rest) != target[initial]:
                        raise AssertionError(('pair forecast', n, t, initial))
                    if rest:
                        pair_losses += 1
                        if not first:
                            first = f'{t^initial:0{n}b}'[::-1]
                total[2] += 1
                if rest:
                    bad += 1
                    total[6] = max(total[6], rest.bit_count()//2)
                else:
                    total[7] = max(total[7], a.bit_length())
            if bool(pair_losses) != (half and width < n//2):
                raise AssertionError(('width forecast', n, t, width))
            if bool(bad) != bool(pair_losses):
                raise AssertionError(('larger sets', n, t))
            total[0] += 1
            total[1] += bool(bad)
            total[3] += bad
            total[4] += len(pairs)
            total[5] += pair_losses
            total[6] = max(total[6], 0)
            total[8] = max(total[8], limit)
            if half:
                details.append((n, f'{t:0{n}b}'[::-1], ones, width, len(pairs),
                                pair_losses, first))
    return [('windows', GROUPS, [(*k, *v) for k, v in sorted(totals.items())]),
            ('balanced', WORDS, sorted(details))]


if __name__ == '__main__':
    tables = sweep()
    write(tables)
    for mode in ('all', 'pair'):
        data = [r for r in tables[0][2] if r[3] == mode]
        print(mode, [sum(x) for x in list(zip(*data))[4:10]])
    for r in tables[0][2]:
        if r[0] == r[1]*2:
            print(*r)
