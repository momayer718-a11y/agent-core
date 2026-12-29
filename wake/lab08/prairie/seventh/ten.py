"""Maximize D over all ten-person calendars by orbit reduction and exact bounds."""
from itertools import permutations, product
from math import prod

from calendar_test import check_round, circle, code, paired, pairings, run, start, table

N = 10
LIMIT = 300_000_000
FIRST = tuple(i ^ 1 for i in range(N))
INITIAL = start(N, 0, 2)


def relabel(row, mapping):
    result = [0] * N
    for i, j in enumerate(row):
        result[mapping[i]] = mapping[j]
    return tuple(result)


def reference():
    # Map infinity to 0, the negative seat to 2, and the other pairs in order.
    names = (1, 4, 6, 8, 2, 3, 9, 7, 5, 0)
    days = tuple(relabel(row, names) for row in circle(N))
    assert days[0] == FIRST
    return days


def symmetries():
    for signals in permutations((0, 1)):
        for zeros in permutations((2, 3, 4)):
            for flips in product((0, 1), repeat=5):
                yield tuple(2 * pair + (side ^ flips[i])
                            for i, pair in enumerate(signals + zeros) for side in (0, 1))


def choices():
    edges = list(pairings(tuple(range(N))))
    rows = [paired(N, row) for row in edges]
    assert len(set(rows)) == prod(range(1, N, 2)) == 945 and rows[0] == FIRST
    containing = {}
    for j, row in enumerate(edges):
        for pair in row:
            containing[pair] = containing.get(pair, 0) | (1 << j)
    full = (1 << len(rows)) - 1
    allowed = []
    for row in edges:
        mask = full
        for pair in row:
            mask &= ~containing[pair]
        allowed.append(mask)
    flat = [tuple(u for edge in row for u in edge)[1:] for row in edges]
    return rows, allowed, flat


def prefixes(rows, allowed):
    index = {row: j for j, row in enumerate(rows)}
    group = list(symmetries())
    assert len(set(group)) == 384

    def representatives(mask, moves):
        while mask:
            j = (mask & -mask).bit_length() - 1
            images = [index[relabel(rows[j], g)] for g in moves]
            fixed = [g for g, image in zip(moves, images) if image == j]
            orbit = set(images)
            assert len(orbit) * len(fixed) == len(moves)
            for i in orbit:
                assert (mask >> i) & 1
                mask ^= 1 << i
            yield j, len(orbit), fixed

    for j, size, subgroup in representatives(allowed[0], group):
        rest = allowed[0] & allowed[j]
        for k, copies, stabilizer in representatives(rest, subgroup):
            assert size * copies * len(stabilizer) == len(group)
            yield j, k, size * copies, rest & allowed[k]


def search(progress=None):
    rows, allowed, flat = choices()
    bounds = []
    best = -1
    prefix_log = []
    nodes = [0] * N
    tried = [0] * N
    kept = [0] * N
    dead = [0] * N
    path = [0] * (N - 1)
    visited = 0

    def improve(plan):
        nonlocal best
        check_round(plan)
        assert plan[0] == FIRST
        old = best
        _, best = run(INITIAL, plan)
        assert best > old
        bounds.append([visited, best, N - 1, code(plan)])
        if progress:
            progress("bound", visited, best, code(plan))

    improve(reference())
    assert best == 110

    def visit(day, mask, x):
        nonlocal visited
        nodes[day] += 1
        if not mask:
            dead[day] += 1
            return
        all_options = mask
        tried[day] += mask.bit_count()
        shift = N - 1 - day
        while mask:
            low = mask & -mask
            mask -= low
            j = low.bit_length() - 1
            visited += 1
            if visited > LIMIT:
                raise RuntimeError("Unresolved after the registered cap")
            b, c, d, e, f, g, h, i, l = flat[j]
            u, v, w, r, s = x[0] + x[b], x[c] + x[d], x[e] + x[f], x[g] + x[h], x[i] + x[l]
            # Each entry occurs twice. Half the L1 norm has this numerator.
            if (abs(u) + abs(v) + abs(w) + abs(r) + abs(s)) << shift <= best:
                continue
            kept[day] += 1
            path[day - 1] = j
            if day == N - 1:
                improve(tuple(rows[t] for t in path))
            else:
                y = [0] * N
                y[0] = y[b] = u
                y[c] = y[d] = v
                y[e] = y[f] = w
                y[g] = y[h] = r
                y[i] = y[l] = s
                visit(day + 1, all_options & allowed[j], y)

    for count, (j, k, weight, rest) in enumerate(prefixes(rows, allowed), 1):
        path[1:3] = j, k
        plan = [FIRST, rows[j], rows[k]]
        x, mass = run(INITIAL, plan)
        before = visited
        previous_best = best
        if (mass << 6) > best:
            visit(4, rest, x)
        prefix_log.append([j, k, weight, mass, previous_best, visited - before, best])
        if progress and count % 50 == 0:
            progress("prefixes", count, visited, best)
    assert sum(tried) == visited
    assert sum(r[2] for r in prefix_log) == sum((allowed[0] & choices_j).bit_count()
                                               for j, choices_j in enumerate(allowed)
                                               if (allowed[0] >> j) & 1)
    usage = [[d, nodes[d], dead[d], tried[d], tried[d] - kept[d], kept[d]]
             for d in range(4, N)]
    return {
        "ten_bounds.csv": table("trial numerator power witness", bounds),
        "ten_prefixes.csv": table("second third multiplicity day3_num input_bound trials output_bound",
                                  prefix_log),
        "ten_search.csv": table("day parents no_choice trials pruned kept", usage),
    }
