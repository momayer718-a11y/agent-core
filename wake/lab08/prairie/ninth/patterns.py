"""Optimize by exact equality patterns, dropping singletons one by one."""
from collections import Counter
from fractions import Fraction as Q
from functools import cache

from joint import events, TOTAL
from sand import csv_text


MODELS = {'labels': (15, 48, 64, 128), 'positions': (255,)}


def partitions(mask):
    if mask == 0:
        yield ()
        return
    bit = mask & -mask
    for p in partitions(mask ^ bit):
        yield (bit, *p)
        for i, b in enumerate(p):
            yield (b | bit, *p[:i], *p[i+1:])


def pattern(word):
    blocks = {}
    for i, e in enumerate(word):
        blocks[e] = blocks.get(e, 0) | (1 << i)
    return tuple(sorted(blocks.values()))


def key(blocks, group):
    return tuple(sorted(tuple((b & g).bit_count() for g in group) for b in blocks))


def text_key(row):
    return '.'.join(''.join(map(str, a)) for a in row)


def dimensions(model, good):
    group = MODELS[model]
    by_block = Counter(pattern(word) for word in good)
    objective = Counter()
    sizes = Counter()
    votes = {}
    for p in partitions(255):
        k = key(p, group)
        value = by_block[tuple(sorted(p))]
        if model == 'labels':
            # Averaging over permutations of the first four slots and
            # over the swap of the next two leaves the objective unchanged.
            assert value == votes.setdefault(k, value)
        sizes[k] += 1
        objective[k] += value
    assert sum(sizes.values()) == 4140 and sum(objective.values()) == 8256
    return sorted(sizes), sizes, objective


def elimination(keys):
    base = [k for k in keys if all(sum(a) > 1 for a in k)]
    idx = {k: i for i, k in enumerate(base)}

    @cache
    def expand(k):
        # w(k) - 1 is a linear combination of the base deviations.
        if k in idx:
            return tuple(Q(i == idx[k]) for i in range(len(base)))
        hit = next(i for i, a in enumerate(k) if sum(a) == 1)
        unit = k[hit]
        rest = k[:hit]+k[hit+1:]
        total = [Q(0)]*len(base)
        for i, b in enumerate(rest):
            merged = tuple(x+y for x, y in zip(b, unit))
            other = tuple(sorted((*rest[:i], *rest[i+1:], merged)))
            total = [x-y for x, y in zip(total, expand(other))]
        return tuple(x/(14-len(rest)) for x in total)

    matrix = {k: expand(k) for k in keys}
    expand.cache_clear()
    return base, matrix


def optimize(keys, objective, sign):
    # Each orbit weight is a dictionary variable. Nonbasic weights start at
    # zero. At termination the reduced costs give a certificate in weights.
    free, coeff = elimination(keys)
    in_basis = [k for k in keys if k not in free]
    offset = {k: 1-sum(coeff[k]) for k in keys}
    assert min(offset.values()) >= 0
    table = [[offset[k], *coeff[k]] for k in in_basis]
    table.append([sign*sum(objective[k]*offset[k] for k in keys)]+[
        sign*sum(objective[k]*coeff[k][j] for k in keys) for j in range(len(free))])
    steps = 0
    while True:
        possible = [(name, j) for j, name in enumerate(free, 1) if table[-1][j] > 0]
        if not possible:
            break
        _, j = min(possible)
        _, _, i = min((table[i][0]/(-table[i][j]), k, i)
                      for i, k in enumerate(in_basis) if table[i][j] < 0)
        row = table[i]
        p = -row[j]
        row[j] = Q(-1)
        updated = [v/p for v in row]
        table[i] = updated
        active = [(c, v) for c, v in enumerate(updated) if v]
        for r, values in enumerate(table):
            if r == i or not values[j]:
                continue
            factor = values[j]
            values[j] = Q(0)
            for c, v in active:
                values[c] += factor*v
        in_basis[i], free[j-1] = free[j-1], in_basis[i]
        steps += 1
    primal = Counter({k: row[0] for k, row in zip(in_basis, table)})
    dual = Counter({k: -v for k, v in zip(free, table[-1][1:])})
    assert min(primal.values()) >= 0 and min(dual.values()) >= 0
    optimum = sign*table[-1][0]
    assert sum(primal[k]*objective[k] for k in keys) == optimum
    assert all(sum((sign*objective[k]+dual[k])*coeff[k][i] for k in keys) == 0
               for i in range(len(free)))
    assert sum(dual.values()) == sign*(optimum-8256)
    return optimum, primal, dual, steps


def results():
    good = events()
    cert, scores = [], []
    for model in MODELS:
        keys, sizes, objective = dimensions(model, good)
        for name, sign in (('min', -1), ('max', 1)):
            best, primal, dual, steps = optimize(keys, objective, sign)
            scores.append((model, name, best, TOTAL, best/8256, len(keys), steps))
            for k in keys:
                cert.append((model, name, text_key(k), sizes[k], objective[k],
                             primal[k], dual[k]))
    return {'range.csv': csv_text('symmetry,goal,event_weight,words,vs_iid,classes,pivots', scores),
            'certificate.csv': csv_text('symmetry,goal,blocks,patterns,event_words,weight,penalty', cert)}


if __name__ == '__main__':
    print(results()['range.csv'])
