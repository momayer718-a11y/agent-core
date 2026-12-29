"""Independent check of the ten-person upper bound using edge sets and pair totals."""
from itertools import permutations, product
from math import factorial

from calendar_test import table


def matchings(remaining):
    if not remaining:
        yield ()
        return
    b = remaining[-1]
    for a in remaining[:-1]:
        rest = tuple(i for i in remaining if i != a and i != b)
        for part in matchings(rest):
            yield tuple(sorted(((a, b),) + part))


def verify_representatives(books, prefix_rows):
    # An ordered list of labeled pairs with each pair independently oriented.
    perms = []
    first = books[0]
    for top in permutations(first[:2]):
        for tail in permutations(first[2:]):
            permuted = top + tail
            for orient in product(*((pair, pair[::-1]) for pair in permuted)):
                perms.append(tuple(i for pair in orient for i in pair))

    lookup = {edges: j for j, edges in enumerate(books)}

    def rename(row, p):
        return lookup[tuple(sorted((min(p[a], p[b]), max(p[a], p[b])) for a, b in row))]

    used = set()
    for record in prefix_rows:
        j, k, size = record[:3]
        images = {(rename(books[j], p), rename(books[k], p)) for p in perms}
        assert len(images) == size and not images.intersection(used)
        used.update(images)
    free = [i for i, item in enumerate(books) if set(first).isdisjoint(item)]
    assert used == {(i, j) for i in free for j in free if set(books[i]).isdisjoint(books[j])}


def independent(prefix_rows, threshold, progress=None):
    books = sorted(matchings(tuple(range(10))))
    assert len(books) == len(set(books)) == 945
    verify_representatives(books, prefix_rows)
    edge_sets = list(map(frozenset, books))
    possible = [{i for i, item in enumerate(books) if es.isdisjoint(item)} for es in edge_sets]
    partners = [{i for i, book in enumerate(books) if (0, a) in book} for a in range(10)]
    counts = [0] * 10
    best_last = 0
    cases = []

    def count_sets(pool, seats):
        # Count completions without consulting the readings or the upper bound.
        if not seats:
            return 1
        p, *others = seats
        return sum(count_sets(pool & possible[j], others) for j in pool & partners[p])

    def assigned(totals, edges):
        z = [None] * 10
        for val, (a, b) in zip(totals, edges):
            z[a] = z[b] = val
        return z

    def check(pool, state, day):
        nonlocal best_last
        counts[day] += len(pool)
        for j in pool:
            edge_list = books[j]
            values = [state[a] + state[b] for a, b in edge_list]
            # Sum of positive pair totals, denominator 2 ** (day-1).
            d = sum(v for v in values if v > 0)
            if day == 9:
                best_last = max(best_last, 2 * d)
            elif d * 2 ** (10 - day) >= threshold:
                check(pool & possible[j], assigned(values, edge_list), day + 1)

    total = 0
    for idx, record in enumerate(prefix_rows):
        j, k, multiplicity, day3 = record[:4]
        z = [1, 1, -1, -1] + [0] * 6
        for pos in (j, k):
            sums = [z[a] + z[b] for a, b in books[pos]]
            z = assigned(sums, books[pos])
        assert sum(v for v in z if v > 0) == day3
        pool = possible[0] & possible[j] & possible[k]
        seats = sorted(set(range(2, 10)) - {books[j][0][1], books[k][0][1]})
        assert len(seats) == 6
        unordered = count_sets(pool, seats)
        total += unordered * multiplicity * factorial(6)
        before = sum(counts)
        if day3 * 64 >= threshold:
            check(pool, z, 4)
        cases.append([j, k, multiplicity, unordered, sum(counts) - before])
        if progress and idx % 100 == 99:
            progress("orbits", idx + 1, total, counts, best_last)
    assert best_last == threshold and total % factorial(8) == 0
    return {
        "ten_check.csv": table("second third multiplicity sets_remaining checks", cases),
        "ten_total.csv": table("ordered unordered upper power day4 day5 day6 day7 day8 day9",
                               [[total, total // factorial(8), best_last, 9, *counts[4:]]]),
    }
