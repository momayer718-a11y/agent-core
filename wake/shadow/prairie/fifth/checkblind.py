"""Independently propagate colors forward for the whole family of schedules."""
from collections import Counter
from itertools import permutations
import json
from math import factorial
from pathlib import Path

from audit import inverse_record
from checkrings import first_reverse, inverse_wiring, layouts


def candidates(n, period):
    if period == 2:
        for a, u in layouts(n):
            yield inverse_wiring(a, u)
        return
    # Fill all A on the remaining cells subject to the last destination b.
    # Keep exactly those with the required period-3 orbit for B.
    for a in range(1, n-1):
        for b in range(2, n):
            if b in (a, a+1):
                continue
            free = [i for i in range(n) if i not in (a, b, 0)]
            for dest in permutations(free):
                if dest[b - 2 - int(b-1 > a)] != a+1:
                    continue
                f = (a,) + dest[:a-1] + (0,) + dest[a-1:] + (b,)
                ia = tuple(f.index(i) for i in range(n))
                ib = f[-1:] + f[:-1]
                assert ia[0] == a and ia[a] == 0
                assert ib[0] == b and ib[b] == a+1 and ib[a+1] == 0
                yield ia, ib


class Replay:
    def __init__(self, w, n):
        self.data = w
        self.n = n
        self.h = h = w["h"]
        self.bad = 0
        self.total = 0
        self.miss = [0, 0]
        self.first = [None, None]
        self.lost = iter(w["lost"])
        # Three banks of bits for the three write schedules.
        self.width = size = 2 ** h
        self.mask = (1 << size) - 1
        self.live = (1 << (3*size)) - 1
        self.writes = [self.live, self.mask << size | self.mask << (2*size)]
        self.writes.extend([self.mask << (2*size)] * (h-2))
        self.switch = []
        self.alts = []
        for j in range(h):
            bits = int(("1" * (2**(h-1-j)) + "0" * (2**(h-1-j))) * (2**j), 2)
            self.switch.append(bits * ((1 << (2*size)) + (1 << size) + 1))
        for first in ("01", "10"):
            self.alts.append(1 << (size + int((first*h)[:h], 2)))

    def banks(self, value):
        return [(value >> (self.width * j)) & self.mask for j in range(3)]

    def run(self, idx, d, p, q):
        self.total += 1
        if d > self.h:
            self.bad += 1
            return
        cells = [0] * self.n
        seen = 0
        for new, orders in zip(self.writes, self.switch, strict=True):
            cells[0] |= new
            # The first return is already recorded before subsequent writes.
            cells = [cells[i] ^ ((cells[i] ^ cells[j]) & orders)
                     for i, j in zip(p, q)]
            seen |= cells[0]
        for k, alt in enumerate(self.alts):
            if not seen & alt:
                self.miss[k] += 1
                if self.first[k] is None:
                    self.first[k] = idx
        lost = self.live & ~seen
        if lost:
            assert next(self.lost) == [idx] + [format(j, "x") for j in self.banks(lost)]
            self.live &= seen

    def finish(self):
        assert next(self.lost, None) is None
        covers = [[format(i, f"0{self.h}b") for i in range(self.width) if (m >> i) & 1]
                  for m in self.banks(self.live)]
        assert self.data["covers_inside"] == covers
        assert self.data["covers_all"] == ([[], [], []] if self.bad else covers)
        assert self.data["outside"] == self.bad
        assert self.miss == self.data["alt_miss_inside"]
        assert self.first == self.data["first_miss_inside"]


def check_blind():
    data = iter(json.loads(Path("blind.json").read_text()))
    original = 0
    fresh = 0
    for r in (2, 3):
        for n in range(r+1, 12):
            row = next(data)
            assert (row["period"], row["n"]) == (r, n)
            tests = [Replay(w, n) for w in row["windows"]]
            assert [w.h for w in tests] == [n-1] + ([n-2] if n%2 == 0 else [])
            hist = Counter()
            for i, (ia, ib) in enumerate(candidates(n, r)):
                p, q, s, d = inverse_record(ia, ib)
                assert p == q == n
                first, second = first_reverse(ia, ib)
                hist[d, first, second] += 1
                left = tuple(ia[t] for t in ib)
                right = tuple(ib[t] for t in ia)
                for w in tests:
                    w.run(i, d, left, right)
            count = factorial(n-2) if r == 2 else (n-3)**2 * factorial(n-4)
            assert hist.total() == row["size"] == count
            assert [[*k, v] for k, v in sorted(hist.items())] == row["counts"]
            for w in tests:
                assert w.total == count
                w.finish()
            if r == 2:
                original += count
                assert tests[0].miss == [0, 0] and tests[0].bad == 0
                if n >= 8:
                    assert list(map(len, tests[0].data["covers_inside"]))[:2] == [0, 2]
            else:
                fresh += count
            print("B, n, total, outside, missed alt, covers within:",
                  r, n, count, tests[0].bad, tests[0].miss,
                  list(map(len, tests[0].data["covers_inside"])), flush=True)
    assert next(data, None) is None
    print("reused, independent:", original, fresh)


if __name__ == "__main__":
    check_blind()
