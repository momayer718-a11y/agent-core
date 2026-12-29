"""Two restrictions on rear writes, a periodic extension and a paired check."""
from itertools import product
from random import Random
from dual import Edges
from seam import at, head, mask, spins, first, PARTS, ADD
from tables import save_new, table


def filter_rear(left, cell, right, x, gated):
    new, event = at(left, cell, right, x)
    if event != "prepare":
        return new, event
    if gated:
        front = left if left[0] == cell[0] else right
        _, c, p, _ = PARTS[ADD[cell[4]][front[4]]]
        if cell[1] == front[1] and (p <= 2 or c != front[2]):
            return new, event
    return cell, "idle"


def initial(n, m, positive):
    x = (1-positive,)*m + (positive,)*(n-m)
    cells = [(s, s, 0, 0, 0) for s in spins(n)]
    cells[0] = (0, 0, 0, 0, 30*positive)
    return x, cells


def only_site(x, cells):
    n = len(x)
    changes = []
    for j, v in enumerate(x):
        new, _ = filter_rear(cells[j-1], cells[j], cells[(j+1) % n], v, False)
        if new != cells[j]:
            changes.append((j, new))
    assert len(changes) == 1
    return changes[0]


def cycle(n, positive):
    x, cells = initial(n, n//2, positive)
    seen, incoming = {}, []
    for t in range(200001):
        key = tuple(cells)
        if key in seen:
            return seen[key], incoming[seen[key]:]
        if t == 200000:
            break
        seen[key] = t
        j, new = only_site(x, cells)
        assert j == (positive + t*(2*positive-1)) % n
        assert mask(cells, 0).bit_count() == mask(cells, 1).bit_count() == 1
        incoming.append((x[j], cells[j]))
        cells[j] = new
    return t, []


def extend(n, positive):
    prefix, tape = cycle(n, positive)
    L = len(tape)
    if not L:
        return (n, positive, prefix, 1, 0, None, None, None, None), []
    assert L % n == 0
    size = n+2*L
    sign = 2*positive-1

    def value(i):
        return tape[i % L]

    def update(rear, site, front):
        x, cell = value(site)
        a, b = value(rear)[1], value(front)[1]
        left, right = (a, b) if positive else (b, a)
        return x, filter_rear(left, cell, right, x, False)[0]

    # All interior triples occur in this same cyclic list. The two wrapping
    # triples have to be checked separately at every phase of the lap.
    for t in range(L):
        assert update(t-1, t, t+1) == value(t)
        assert update(t+size-2, t+size-1, t) == value(t+size-1)
        assert update(t+size-1, t, t+1) == value(t+size) != value(t)
        assert value(t)[0] == value(t+n)[0]
    layers = []
    for k in (0, 1):
        def equal(a, b):
            return int(value(a)[1][k] == value(b)[1][k])
        sums = [0]
        for t in range(size+L):
            sums.append(sums[-1] + equal(t, t+1))
        counts = {sums[t+size-1]-sums[t]+equal(t+size-1, t) for t in range(L)}
        assert len(counts) == 1 and counts.pop() == 1 + 2*sums[L]
        layers.append(1+2*sums[L])
    assert layers[0] == 1 and layers[1] > 1
    literal = 0
    short = []
    if n == 3:
        ring = [value((j*sign) % size) for j in range(size)]
        x = [pair[0] for pair in ring]
        cells = [pair[1] for pair in ring]
        before = cells.copy()
        assert int(2*sum(x) > size) == positive
        for t in range(L):
            j, new = only_site(x, cells)
            assert j == sign*t % size
            assert [mask(cells, k).bit_count() for k in (0, 1)] == layers
            short.append((positive, t, j, x[j], *cells[j], *new))
            cells[j] = new
            literal += 1
        # One period advances the reading frame by L. Compare after rotation.
        assert all((x[(j+sign*L) % size], cells[(j+sign*L) % size]) == (x[j], before[j])
                   for j in range(size))
    return (n, positive, prefix, 0, L, size, *layers, literal), short


def paired(n, m, r):
    rng = Random(56000000 + 100000*n + 100*m + r)
    x, original = initial(n, m, 1)
    sparse = original.copy()
    edge_account = Edges.project(sparse)
    edge = prep = reduced = moves = both = judges = attempts = 0
    for t in range(1, 100*n*n+1):
        front = rng.randrange(2)
        j = (edge+front) % n
        next_site = (j+1) % n
        if front:
            rear = sparse[edge]
            _, c, p, _ = head(sparse, edge)
            opportunity = rear[1] == sparse[j][1] and (p <= 2 or c != sparse[j][2])
            both += opportunity
            attempts += (rear[1] == sparse[j][1] and p in (1, 2))
        a, e1 = at(original[j-1], original[j], original[next_site], x[j])
        b, e2 = filter_rear(sparse[j-1], sparse[j], sparse[next_site], x[j], True)
        e3 = edge_account.tick(j, x[j], gated=True)
        assert e2 == e3 and a[:2] == b[:2] and a[3] == b[3]
        original[j], sparse[j] = a, b
        edge_account.check_neighborhood(j, sparse)
        if front:
            assert e1 == e2 and e1 not in ("chase", "heal", "idle", "pair", "prepare")
            moves += 1
            judges += e2 == "judge"
            edge = j
        else:
            assert e1 == "prepare" and e2 in ("idle", "prepare")
            prep += 1
            reduced += e2 == "prepare"
        d, _, p, _ = head(sparse, edge)
        d0, _, p0, _ = head(original, edge)
        assert d == d0 == 1 and p == p0
        if judges == 4:
            break
    assert edge_account == Edges.project(sparse)
    if judges == 4:
        assert moves == n*(m+2)*attempts + judges
        assert both == attempts + judges
    return n, m, r, t, judges, int(judges < 4), attempts, moves, both, prep, reduced


def outputs():
    lifts, tapes = [], []
    for n, positive in product(range(3, 12, 2), range(2)):
        row, example = extend(n, positive)
        lifts.append(row)
        tapes.extend(example)
    runs = []
    groups = []
    for n in (5, 9, 17, 33, 65):
        for m in (0, n//2):
            data = [paired(n, m, r) for r in range(32)]
            runs.extend(data)
            groups.append((n, m, *map(sum, zip(*(row[3:] for row in data)))))
    fields = "endpoint_ticks shifts cut attempts moves two_writers prep gated_prep"
    return {
        "stretch.csv": table("n plus prefix cut L N H M literal_moves", lifts),
        "stretch_example.csv": table("plus step site x s t stamp live reg s2 t2 stamp2 live2 reg2", tapes),
        "paired.csv": table("n m rep " + fields, runs),
        "paired_summary.csv": table("n m " + fields, groups),
    }


if __name__ == "__main__":
    save_new(outputs())
