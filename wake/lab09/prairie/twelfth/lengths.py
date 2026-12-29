"""Independent path totals via multiplicities, gap lengths and lap counts."""
from csv import DictReader
from io import StringIO
from itertools import product
from math import comb
from pathlib import Path
from tables import table, save_new


def h_cases(n):
    # Each proper subset of k incident bonds imposes k independent parity tests.
    for bits in range(1, 2**n):
        active = [i for i in range(n) if bits & (1 << i)]
        k = len(active)
        if k % 2 == 0:
            continue
        if k == n:
            yield 2*(2**n), 0, 0, k//2, 0
            continue
        for arrows in product((-1, 1), repeat=k):
            pool = dict(zip(active, arrows))
            steps = 0
            while len(pool) >= 3:
                shared = [i for i in pool if (i-1) % n in pool]
                if shared:
                    j = min(shared)
                    del pool[j], pool[(j-1) % n]
                else:
                    i = min(pool)
                    d = pool.pop(i)
                    candidates = [((j-i)*d) % n for j in pool]
                    gap = min(candidates)
                    steps += gap-1
                    del pool[(i+gap*d) % n]
            yield 2**(n-k+1), steps, steps, k//2, 0


def m_cases(n):
    # A and B are passed, B is then pushed to C. A retains a new stamp.
    for bits in range(1, 2**n):
        if bits.bit_count() % 2 == 0:
            continue
        for d in (-1, 1):
            for marks in range(1 << n):
                trail = {i for i in range(n) if bits & (1 << i)}
                cursor = steps = preps = 0
                stamps = marks
                while len(trail) >= 3:
                    dist = sorted(((i-cursor)*d) % n for i in trail)
                    a, b, c = [(cursor+d*u) % n for u in dist[:3]]
                    dest = (a + (d > 0)) % n
                    src = (b + (d > 0)) % n
                    value = 1 - ((stamps >> src) & 1)
                    preps += 1 + value
                    stamps = (stamps & ~(1 << dest)) | (value << dest)
                    steps += dist[2]
                    trail -= {b, c}
                    cursor = c
                # Two t polarities, two starting expectations, five phases.
                yield 20, steps, preps, 0, 0


def lap_cases(n):
    for plus in range(n+1):
        m = min(plus, n-plus)
        right = int(2*plus > n)
        for d, c, p, live in product(range(2), range(2), range(5), range(2)):
            steps = 2*(n*(m+2)+1)
            turns = int(d != right)
            if c == 0 and p in (1, 2):
                steps += 1
                turns = int(d != p-1) + int(p-1 != right)
            if c == 0 and p in (3, 4):
                steps += (m+1)*n+1 if live else n
            yield comb(n, plus), steps, c, 0, turns


def totals(n, variants):
    num = ticks = hi = prep = moves = flips = 0
    for weight, s, p, k, r in variants(n):
        num += weight
        ticks += weight*(s+p+k)
        hi = max(hi, s+p+k)
        prep += weight*p
        moves += weight*s
        flips += weight*r
    return num, ticks, hi, prep, moves, flips


def outputs():
    rows = []
    methods = {"H": h_cases, "M": m_cases, "lap": lap_cases}
    raw = Path("paths.csv").read_text(encoding="utf-8")
    fields = "cases ticks max_ticks prepares moves turns"
    for row in DictReader(StringIO(raw)):
        n = int(row["n"])
        data = totals(n, methods[row["stage"]])
        check = tuple(int(row[c]) for c in fields.split())
        assert data == check, (row["stage"], n, data, check)
        assert data[2] <= int(row["cap"]) and int(row["cut"]) == 0
        assert int(row["complete"]) == data[0]
        rows.append((row["stage"], n, *data))
    return {"lengths.csv": table("stage n " + fields, rows)}


if __name__ == "__main__":
    save_new(outputs())
