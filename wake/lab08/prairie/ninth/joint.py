"""Eight-day laws with uniform projections on every seven positions."""
from collections import Counter, defaultdict
from fractions import Fraction as Q
from itertools import combinations, permutations, product
from math import prod

from sand import Sand, csv_text


WORLD = Sand(6)
ARM = WORLD.jobs[:8]
TIP = WORLD.jobs[8:]
assert all(min(WORLD.edge[e]) < 2 for e in ARM)
assert all(min(WORLD.edge[e]) >= 2 for e in TIP)
TOTAL = 14**8
RADIX = (6,)*4 + (8,)*4
SCALE = 12*prod(RADIX)
STAR = -1


def histories():
    for group in combinations(range(2, 6), 2):
        group2 = tuple(x for x in range(2, 6) if x not in group)
        first = tuple(WORLD.bit[0, i] for i in group)
        second = tuple(WORLD.bit[1, i] for i in group2)
        for past in permutations(first+second):
            a, b = (group, group2) if past[0] in first else (group2, group)
            j = next(i+1 for i, x in enumerate(past) if WORLD.edge[x][1] in b)
            yield past, WORLD.bit[a], WORLD.bit[b], j


def events():
    # Recreate the event by actual paths, independently of the weight formulas.
    eligible = set()
    for word in product(WORLD.jobs, repeat=4):
        graph = sum(WORLD.history(word))
        if WORLD.linked(graph):
            continue
        if all(sum(bool(e & graph) for e in ARM if WORLD.edge[e][0] == root) >= 2
               for root in (0, 1)):
            eligible.add(word)
    assert eligible == {p for p, *_ in histories()}
    good = set()
    for past in eligible:
        dates = WORLD.history(past)
        for future in product(TIP, repeat=4):
            graph = WORLD.replay(dates, future)[-1][2]
            if WORLD.linked(graph):
                assert not WORLD.linked(WORLD.replay(dates, future, True)[-1][2] & ~1)
                assert not WORLD.linked(WORLD.replay((0,)*4, future)[-1][2])
                good.add(past+future)
    return good


def lower():
    # The first four signs only distinguish the two terminals. The last
    # four use a single class for all six pairs of tips.
    result = {}
    for prefix in product(ARM, repeat=4):
        sign = (-1)**sum(WORLD.edge[x][0] for x in prefix)
        # Here collapse the six tips-only labels to representative 0.
        for suffix in product((0, STAR), repeat=4):
            k = suffix.count(STAR)
            result[prefix+suffix] = -sign*(-3)**k*(SCALE//4**k)
    return result


def matrix(i, j, a, b):
    kinds = int(i in (a, b)) + int(j in (a, b))
    return (21, 42, 0)[kinds]  # in units of 1/12


def upper():
    # Start with deviations from weight one on the 8^4 by 6^4 inner block.
    entries = {}
    for past, a, b, deadline in histories():
        for x, y, z in product(TIP, repeat=3):
            w = 12
            if deadline == 2:
                if x == b:
                    w = matrix(y, z, a, b)
            elif x == b or y == b:
                w = matrix(y if x == b else x, z, a, b)
            elif set(WORLD.edge[b]) <= set(WORLD.edge[x]+WORLD.edge[y]):
                w = 28
            if w != 12:
                entries[past+(a, x, y, z)] = (w-12)*(SCALE//12)
    # Balance each old or new line on its complementary labels.
    for i in reversed(range(8)):
        extra = Counter()
        for k, delta in entries.items():
            assert delta % RADIX[i] == 0 and k[i] != STAR
            extra[k[:i]+(STAR,)+k[i+1:]] -= delta//RADIX[i]
        entries.update((k, v) for k, v in extra.items() if v)
    return entries


def compress(word, law):
    def symbol(i, x):
        if x not in (ARM if i < 4 else TIP):
            return STAR
        return 0 if law == 'low' and i >= 4 else x
    return tuple(symbol(i, x) for i, x in enumerate(word))


def mult(i, v):
    if v == STAR:
        return RADIX[i]
    return 6 if v == 0 else 1


def verify_law(name, deviations, good):
    # Missing cells have weight one. Count the represented full words.
    weights = Counter({SCALE: TOTAL})
    for key, delta in deviations.items():
        copies = prod(mult(i, v) for i, v in enumerate(key))
        assert SCALE+delta >= 0
        weights[SCALE] -= copies
        weights[SCALE+delta] += copies
    assert weights[SCALE] >= 0 and sum(weights.values()) == TOTAL
    assert sum(k*v for k, v in weights.items()) == SCALE*TOTAL

    checks = []
    for i in range(8):
        residuals = defaultdict(int)
        for key, delta in deviations.items():
            short = key[:i]+key[i+1:]
            residuals[short] += mult(i, key[i])*delta
        assert all(x == 0 for x in residuals.values())
        affected = sum(prod(mult(j+(j >= i), v) for j, v in enumerate(k)) for k in residuals)
        assert affected <= 14**7
        checks.append((name, i+1, 14**7, affected, 0))

    mass = Counter()
    for word in good:
        mass[word[:-1]] += SCALE+deviations.get(compress(word, name), 0)
    assert all(0 <= x <= 14*SCALE for x in mass.values())
    if name == 'high':
        assert all(x == 14*SCALE for x in mass.values())
    return ((name, Q(sum(mass.values()), SCALE), TOTAL,
             Q(min(weights), SCALE), Q(max(weights), SCALE)),
            checks, [(name, Q(k, SCALE), n) for k, n in sorted(weights.items()) if n])


def laws():
    good = events()
    last = Counter(k[:-1] for k in good)
    assert Counter(last.values()) == {4: 336, 6: 1152}
    bounds, lines, weights = [], [], []
    for name, fn in (('low', lower), ('iid', dict), ('high', upper)):
        b, c, h = verify_law(name, fn(), good)
        bounds.append(b)
        lines.extend(c)
        weights.extend(h)
    assert [b[1] for b in bounds] == [0, 8256, 14*len(last)]
    return {'bounds.csv': csv_text('law,event_weight,words,min_weight,max_weight', bounds),
            'margins.csv': csv_text('law,omitted_slot,all_lines,changed_lines,nonzero_residuals', lines),
            'weights.csv': csv_text('law,weight,words', weights)}


if __name__ == '__main__':
    for result in laws().values():
        print(result, end='')
