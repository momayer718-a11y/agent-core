"""Independent reset-word audit and direct physical examples of distinct sectors."""
from collections import Counter
from functools import cache
from itertools import combinations, product
from solo import at, equal_edges, read, paint, pack, words
from tables import save_new, table


@cache
def allowed(k, index, good, bad):
    """Bit set of temporal reset words accepted by one segment, by trial."""
    if k == 1:
        while good and bad:
            good -= 1
            bad -= 1
        return int(not bad)
    period = k-1
    found = 0
    for pattern in range(1, 1 << period):
        steps = [(index+j*k) % period for j in range(period)]
        start = next(j for j, t in enumerate(steps) if pattern >> t & 1)
        for t in steps[start:] + steps[:start]:
            if pattern >> t & 1:
                have, opposite = good, bad
                need_reset = False
            else:
                if opposite and not have:
                    break
                need_reset = not (have and opposite)
                have = max(0, have-1)
                opposite = max(0, opposite-1)
            if need_reset != bool((pattern >> ((t+1) % period)) & 1):
                break
        else:
            found |= 1 << pattern
    return found


def arithmetic(counts):
    b = counts[0][1]
    return ((len(counts)-1) % (b+2) == 0 and
            all(v == b and u >= v for u, v in counts))


def masks(n, edges, d):
    sign = 2*d-1
    order = sorted(edges, reverse=not d)
    out = []
    for e, f in zip(order, order[1:]+order[:1]):
        size = (sign*(f-e)) % n or n
        out.append(sum(1 << ((e+d+sign*j) % n) for j in range(size)))
    return out


def sector_audit():
    for n in (3, 5, 7, 9):
        for k in range(1, n+1, 2):
            cases = passed = mixed = mismatch = 0
            for d in range(2):
                for edges in combinations(range(n), k):
                    pieces = masks(n, edges, d)
                    assert sum(pieces) == (1 << n)-1
                    for x in range(1 << n):
                        against = x if d == 0 else (1 << n)-1-x
                        sizes = []
                        possible = -1
                        for i, bits in enumerate(pieces):
                            bad = (bits & against).bit_count()
                            good = bits.bit_count()-bad
                            sizes.append((good, bad))
                            possible &= allowed(k, i, good, bad)
                        cases += 1
                        passed += bool(possible)
                        mixed += bool(possible) and 0 < x < (1 << n)-1
                        mismatch += bool(possible) != arithmetic(sizes)
            yield n, k, cases, passed, mixed, mismatch


def build(x, start, d, many):
    n = len(x)
    first_edge = (start-d) % n
    sizes = [3] + [2]*6 if many else [n]
    marks, expectation, live = set(), [0]*n, [0]*n
    sign = 2*d-1
    point = start
    for i, width in enumerate(sizes):
        marks.add((point-d) % n)
        sites = [(point+sign*j) % n for j in range(width)]
        b = sum(x[j] != d for j in sites)
        phase = i % (b+2)
        expectation[sites[-1]] = int(phase == 0)
        if phase:
            remaining = [phase-1, phase-1]
            for j in sites:
                if remaining[x[j]]:
                    remaining[x[j]] -= 1
                else:
                    live[j] = 1
        point = (point+sign*width) % n
    s, t = paint(n, {first_edge}), paint(n, marks)
    incoming = pack(d, 0, 0 if many else d+1, 0)
    return [(s[i], t[i], expectation[i], live[i], incoming if i == start else 0)
            for i in range(n)]


def projection(cells):
    (edge,) = equal_edges(cells, 0)
    return edge, read(cells, edge), equal_edges(cells, 1), words(cells, 2), words(cells, 3)


def prepared(n=15):
    assert n == 15
    for d, start, bad in product(range(2), range(n), product(range(3), *([range(2)]*6))):
        sign = 2*d-1
        x = [d]*n
        for offset, j in zip((0, 3, 5, 7, 9, 11, 13), bad):
            x[(start+(offset+j)*sign) % n] = 1-d
        rings = [build(x, start, d, q) for q in (False, True)]
        original = [projection(c) for c in rings]
        assert [len(o[2]) for o in original] == [1, 7]
        e = (start-d) % n
        for step in range(135):
            j = (e+d) % n
            rear = (e+1-d) % n
            for cells in rings:
                assert read(cells, e)[0] == d
                rear_new, evt = at(cells[rear-1], cells[rear], cells[(rear+1) % n], x[rear])
                assert rear_new == cells[rear] and evt == "idle"
                old = cells[j]
                new, evt = at(cells[j-1], old, cells[(j+1) % n], x[j])
                assert new[0] != old[0] and new[1] == old[1]
                assert evt in ("count", "reset", "inside")
                cells[j] = new
            e = (e+sign) % n
        assert [projection(c) for c in rings] == original
        yield d, start, "".join(map(str, x)), sum(1 << i for i in original[1][2]), 135


def block_control():
    n, d, ones = 15, 1, sum(1 << j for j in range(7, 15))
    tried = compatible = 0
    for edges in combinations(range(n), 7):
        sizes = [((u & ones).bit_count(), (u & ~ones).bit_count()) for u in masks(n, edges, d)]
        tried += 1
        compatible += arithmetic(sizes)
    return tried, compatible


def probe():
    x = list(map(int, "011"+"01"*6))
    for many, change in product((False, True), repeat=2):
        cells = build(x, 0, 1, many)
        if change:
            s, t, w, l, q = cells[2]
            cells[2] = s, t, w ^ 1, l, q
        for tick, j in enumerate([-1, 0, 1, 2, 2, 2, 3, 3]):
            evt = "initial"
            if tick:
                cells[j], evt = at(cells[j-1], cells[j], cells[j+1], x[j])
            edge, task, m, w, l = projection(cells)
            yield (7 if many else 1, int(change), tick, j, evt, edge, *task,
                   sum(1 << i for i in m), words(cells, 0), words(cells, 1), w, l,
                   ".".join(str(row[4]) for row in cells))


def outputs():
    audit = list(sector_audit())
    rows = list(prepared())
    count = Counter(r[2] for r in rows)
    tested, eligible = block_control()
    return {
        "sectors.csv": table("n k cases pass mixed_pass mismatch", audit),
        "prepared.csv": table("plus start input marks7 matched_moves", rows),
        "prepared_summary.csv": table("pairs distinct_inputs min_multiplicity max_multiplicity "
                                      "block_tried block_admitted",
                                      [(len(rows), len(count), min(count.values()),
                                        max(count.values()), tested, eligible)]),
        "intervene.csv": table("initial_k edit tick site action H D F P Z M s t w l registers", probe()),
    }


if __name__ == "__main__":
    save_new(outputs())
