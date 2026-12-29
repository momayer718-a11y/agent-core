"""IID site clocks and two exactly site-balanced periodic schedules."""
from collections import Counter
from itertools import product
from random import Random
from dual import Edges
from seam import at, spins, head, mask, first
from tables import save_new, table

SIZES = (5, 9, 17, 33, 65)
COLUMNS = ("n group run input start_H start_M first_H first_M first_reset certified "
           "cut observed idle prepare pair moves solo wrong last_wrong end_H end_M")


def start(n, a, r):
    rng = Random(12000000 + 100000*n + 100*a + r)
    m = n//2
    x = (0,)*m + (1,)*(n-m)
    if a == 0:
        return x, [(0,)*5]*n
    if a == 2:
        return x, [(s, s, 0, 0, 0) for s in spins(n)]
    if a == 1:
        x = tuple(i % 2 for i in range(n))
    if a == 3:
        x = tuple(rng.randrange(2) for _ in range(n))
    rows = []
    for _ in range(n):
        w, q = divmod(rng.randrange(960), 60)
        rows.append((w >> 3, (w >> 2) & 1, (w >> 1) & 1, w & 1, q))
    return x, rows


def sample(n, a, r):
    x, cells = start(n, a, r)
    sites = Random(34000000 + 100000*n + 100*a + r)
    y = Edges.project(cells)
    start_h, start_m = len(y.cargo), len(y.marks)
    win = int(2*sum(x) > n)
    first_h = 0 if start_h == 1 else None
    first_m = 0 if start_m == 1 else None
    begin = end = None
    idle = preps = pairs = moves = wrong = solo = 0
    last = None
    for t in range(1, 12*n**3+1):
        j = sites.randrange(n)
        old, left, right = cells[j], cells[j-1], cells[(j+1) % n]
        if old[0] != left[0] and old[0] != right[0]:
            assert j not in y.cargo and (j-1) % n not in y.cargo
            idle += 1
            continue
        new, event = at(left, old, right, x[j])
        both = first_h is not None and first_m is not None
        e2 = y.tick(j, x[j])
        assert e2 == event, (n, a, r, t, event, e2)
        cells[j] = new
        y.check_neighborhood(j, cells)
        if event == "prepare":
            preps += 1
        elif event == "pair":
            pairs += 1
        else:
            assert event != "idle"
            moves += 1
            if first_h is not None:
                solo += 1
                if int(left[0] == old[0]) != win:
                    wrong += 1
                    last = t
        if first_h is None and len(y.cargo) == 1:
            first_h = t
        if first_m is None and len(y.marks) == 1:
            first_m = t
        if both and begin is None and event in ("heal", "clear"):
            begin = t
        if begin is not None and event == "judge":
            assert next(iter(y.cargo.values()))[0] == win
            end = t
            break
    assert y == Edges.project(cells)
    assert idle + preps + moves + pairs == t
    return (n, a, r, "".join(map(str, x)), start_h, start_m, first_h, first_m,
            begin, end, int(end is None), t, idle, preps, pairs, moves, solo, wrong,
            last, len(y.cargo), len(y.marks))


def summarize(rows):
    for n, a in product(SIZES, range(4)):
        subset = [dict(zip(COLUMNS.split(), row)) for row in rows if row[:2] == (n, a)]
        certs = sorted(r["certified"] for r in subset if not r["cut"])
        k = (len(subset)-1)//2
        yield (n, a, len(subset), len(certs), len(subset)-len(certs),
               certs[k] if len(certs) > k else None, max(r["observed"] for r in subset),
               sum(r["wrong"] > 0 for r in subset), sum(r["wrong"] for r in subset),
               sum(r["observed"] for r in subset))


def intervention():
    for p in (3, 5, 7, 9):
        n = 3*p
        x = ((0,)*(p//2) + (1,)*(p-p//2))*3
        cells = [(0,)*5]*n
        visits = Counter()
        counts = []
        for _ in range(2*n):
            for i in range(p):
                for j in (i, i+p, i+2*p):
                    visits[j] += 1
                    cells[j], _ = at(cells[j-1], cells[j], cells[(j+1) % n], x[j])
                assert cells[:p] == cells[p:2*p] == cells[2*p:]
                counts.append(mask(cells, 0).bit_count())
        assert min(counts) >= 3
        yield ("tiles", n, 2*n*n, min(visits.values()), max(visits.values()),
               len(counts), min(counts), max(counts), None)
    for n in SIZES:
        x, cells = start(n, 2, 0)
        visits = Counter()
        bad = 0
        for step in range(4*n*n):
            edge = first(mask(cells, 0))
            d = head(cells, edge)[0]
            bad += d == 0
            for j in ((edge+1-d) % n, (edge+d) % n):
                visits[j] += 1
                cells[j], _ = at(cells[j-1], cells[j], cells[(j+1) % n], x[j])
            assert mask(cells, 0) == 1 << ((edge-1) % n)
        assert bad == 4*n*n and set(visits.values()) == {8*n}
        yield ("rear_first", n, 8*n*n, min(visits.values()), max(visits.values()),
               bad, 1, 1, bad)


def outputs():
    rows = [sample(n, a, r) for n, a, r in product(SIZES, range(4), range(16))]
    return {
        "clocks.csv": table(COLUMNS, rows),
        "clock_summary.csv": table("n group trials completed cut med_cert max_seen "
                                   "ever_wrong wrong_steps ticks", summarize(rows)),
        "fair.csv": table("schedule n ticks min_per_site max_per_site observations "
                          "min_H max_H wrong_steps", intervention()),
    }


if __name__ == "__main__":
    save_new(outputs())
