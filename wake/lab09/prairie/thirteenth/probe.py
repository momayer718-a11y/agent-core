"""Controlled trajectories and cut certificates on every four-neighbor class."""
from csv import DictReader
from itertools import combinations, permutations, product
from pathlib import Path
from common import bits, listed, new, table
from phase import tick
from regular import layers


def drive(near, start, point):
    errors = 0
    n = len(near)
    for commands in product(range(3), repeat=5):
        x = start
        for t, value in enumerate(commands, 1):
            y = list(tick(near, x))
            y[point] = value
            if any(y[i] != (start[i]+t) % 3 for i in range(n) if i != point):
                errors += 1
            x = y
    return errors


def hold(near, x, i):
    y = list(tick(near, x))
    y[i] = x[i]
    return y


def single(near, start, i):
    x = hold(near, start, i)
    for t in range(2, 7):
        x = tick(near, x)
        if any(x[v] != (k+t+(v == i)) % 3 for v, k in enumerate(start)):
            return False
    return True


def successive(near, start, i, j):
    x = hold(near, start, i)
    y = hold(near, x, j)
    z = tick(near, y)
    assert all(x[v] == (q+1) % 3 and y[v] == (q+2) % 3
               for v, q in enumerate(start) if v not in (i, j))
    return sum(1 << v for v in range(len(start)) if v not in (i, j) and z[v] == y[v])


def cuts(near):
    n = len(near)
    best = 4*n
    count = 0
    for part in combinations(range(n), n//2):
        mask = sum(1 << j for j in part)
        score = sum((near[i] & ~mask).bit_count() for i in part)
        best = min(best, score)
        count += 1
    triangles = sum(1 for a, b, c in combinations(range(n), 3)
                    if near[a] >> b & 1 and near[b] >> c & 1 and near[c] >> a & 1)
    return count, best, triangles


def subjects():
    with Path("classes.csv").open(encoding="utf-8", newline="") as f:
        for row in DictReader(f):
            if row["d"] == "2":
                p, a, b, c, split, erase = [int(row[k]) for k in ("p", "A", "Bmat", "C", "B", "E")]
                yield (p, a, b, c), layers(p, (a, b, c)), split, erase


def run():
    results, replies = [], []
    for k, (key, near, split, erase) in enumerate(subjects()):
        p = key[0]
        n = len(near)
        start = tuple(j//p for j in range(n))
        controlled = sum(drive(near, start, i) for i in range(n))
        slips = sum(not single(near, start, i) for i in range(n))
        total, h, triangles = cuts(near)
        original = [sum(1 << j for j in bits(near[i]) if start[j] == (start[i]+1) % 3)
                    for i in range(n)]
        decoded = [0]*n
        extra = missing = 0
        for i, j in permutations(range(n), 2):
            waited = successive(near, start, i, j)
            pair = (1 << i) | (1 << j)
            expected = sum(1 << u for u, row in enumerate(original) if row == pair)
            missing += (expected & ~waited).bit_count()
            extra += (waited & ~expected).bit_count()
            for v in bits(waited):
                decoded[v] |= pair
            replies.append((k, i, j, waited))
        results.append((k, *key, split, erase, total, h, triangles, int(h > 4*erase),
                        int(split > triangles+p//2), n*243, controlled, n, slips, n*(n-1),
                        missing, extra, int(decoded != original), listed(decoded)))
    return results, replies


def scale():
    # Only small integers representing analytic bounds are computed.
    # No permutation or graph is generated at these large sizes.
    assert 16**16 < 64 * 15**15
    for i in range(11):
        q = 1 << i
        exponent = 4*q+8
        p = 1 << exponent
        bad_cut_power = 6*(exponent+1)-3*p//8
        short_cap = 32*(8**q-1)//7
        e_lower = p//64-12
        b_upper = p//(q+1)+short_cap+24
        good = (bad_cut_power <= -3 and p*p >= 8 and
                e_lower*128 >= p and b_upper*(q+1) <= 2*p)
        yield q, exponent, bad_cut_power, short_cap, e_lower, b_upper, int(good)


def outputs():
    results, replies = run()
    return {
        "probe.csv": table("case p A Bmat C B E cuts h triangles cut_fail triangle_fail "
                           "drives changed single slip_error ordered missing extra wiring_error "
                           "reconstructed", results),
        "responses.csv": table("case first second waited", replies),
        "bounds.csv": table("q log2p cut_power short_cap E_lower B_upper pass", scale()),
    }


if __name__ == "__main__":
    new(outputs())
