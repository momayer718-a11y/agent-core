"""Read-only offline verification. Run with python3.14 -B verify.py."""
from collections import Counter
from contextlib import redirect_stdout
from fractions import Fraction
from io import StringIO
from itertools import permutations, product
from math import comb
from pathlib import Path
import sys

sys.dont_write_bytecode = True
if not __debug__:
    raise RuntimeError('Assertions must be enabled')

import absorb
import components
import direct
import reach
import rounds
import signed

ROOT = Path(__file__).resolve().parent


def replay(name, job, *args):
    print('replaying', name, flush=True)
    with redirect_stdout(StringIO()) as buffer:
        job(*args)
    result = buffer.getvalue()
    assert result.encode('utf-8') == (ROOT / (name + '.txt')).read_bytes(), name
    return [line.split() for line in result.splitlines() if line]


def numbers(rows):
    return [list(map(int, row)) for row in rows if row[0].isdigit()]


def totals(rows):
    return [sum(col) for col in zip(*numbers(rows), strict=True)]


def check_reach():
    rejected = replay('frame_error', reach.main, 1)
    assert totals(rejected)[8:10] == [16, 55782]
    assert ['#', '4', '3', 'missing', '012', '-', '0'] in rejected
    results = replay('reach', reach.main)
    assert totals(results)[3:] == [1416198, 1416198, 1387168, 132051, 132041, 0, 0, 7927638]
    other = replay('components', components.main)
    assert [r[1:] for r in other if r[0] == 'R'] == [r for r in results if r[0].isdigit()]
    assert totals(other)[2:] == [1416198, 23116, 3308, 54, 0, 1388770, 1388386,
                                 125459, 101852004, 0]
    assert [(m, n) for m, n, *_ in numbers(other)] == list(product(range(4, 8), range(3, 9)))
    for m, n, size, _, _, sinks, _, retain, all_far, triple, _, _ in numbers(other):
        cells = [r for r in numbers(results) if r[:2] == [m, n]]
        assert [row[2] for row in cells] == list(range(n + 1))
        assert size == m ** (n - 1) == sum(row[3] for row in cells)
        assert sum(row[-1] for row in cells) == n * (m - 1) ** 2 * m ** (n - 3)
        assert sinks == 2 * (n // m) + 1
        initial = size - cells[0][3]
        # An extreme with r far edges exists in either orientation iff m divides n-3r.
        extreme = sum(2 * comb(n, r) for r in range(1, n + 1) if (n - 3 * r) % m == 0)
        assert all_far == (initial - extreme if m >= 5 else 0)
        assert retain == (initial - 2 * n * ((n - 3) % m == 0) if m >= 5 else 0)
        assert triple == (initial if m == n and m >= 5 else 0)


def check_assignments():
    rows = replay('signed', signed.main)
    assert totals(rows)[2:5] == [4175504, 3246474, 3246474]
    assert max(r[5] for r in numbers(rows)) == 58
    assert len(numbers(rows)) == 20
    for m, n, total, predicted, found, depth, *errors in numbers(rows):
        assert not any(errors)
        # Count signed sums by convolution, independently of the state ranking.
        counts = Counter({0: 1})
        for _ in range(n):
            updated = Counter()
            for k, count in counts.items():
                for d in range(2 - m, m - 1):
                    updated[k + d] += count
            counts = updated
        assert total == sum(c for k, c in counts.items() if k % m == 0)
        assert predicted == found == sum(c for k, c in counts.items() if k % m == 0 and abs(k) <= n)
        hist = [r for r in rows if r[:3] == ['D', str(m), str(n)]]
        assert max(len(r) - 5 for r in hist) == depth
        assert sum(sum(map(int, r[4:])) for r in hist) == found
        for r in hist:
            assert sum(map(int, r[4:])) == counts[m * int(r[3])]
    small = replay('direct', direct.main)
    assert totals(small)[2:] == [5452, 41202, 18580, 0, 0]
    assert [r for r in rows if r[0] == 'D' and int(r[2]) <= 5] == [
        r for r in small if r[0] == 'D']


def check_five():
    fixed = replay('rounds', rounds.main)
    random = replay('absorb', absorb.main)
    by_order = {p: tuple(map(int, rest)) for p, *rest in fixed if p.isdigit()}
    chance = {p: Fraction(r[-1]) for p, *r in random if p.isdigit()}
    assert len(by_order) == len(chance) == 625
    assert totals(fixed)[1:] == [1500, 40140, 33360]
    assert sum(all(row) for row in by_order.values()) == 60
    assert min(p for p, row in by_order.items() if all(row)) == '00123'
    assert by_order['00123'] == (1, 93, 26)
    assert chance['00123'] == Fraction(7253, 78162)
    assert [p for p, row in by_order.items() if row[2] == 120] == ['02413', '03142']
    assert chance['00021'] == Fraction(2105, 78162)
    assert chance['00432'] - chance['00021'] == Fraction(13227, 26054)
    assert random[-1][:4] == ['widest', '0', '1', '00021'] and random[-1][5] == '00432'
    # Second implementation: act on the edge gaps with no position symmetry.
    names = {}
    for p in by_order:
        x = list(map(int, p))
        names[tuple((x[(i + 1) % 5] - x[i]) % 5 for i in range(5))] = p
    assert len(names) == 625
    nxt = {}
    for d in names:
        for i in range(5):
            e = list(d)
            if d[i - 1] != 1 and d[i] != 4:
                e[i - 1] = (e[i - 1] + 1) % 5
                e[i] = (e[i] - 1) % 5
            nxt[d, i] = tuple(e)
    for d, p in names.items():
        assert 5 * chance[p] == sum(chance[names[nxt[d, i]]] for i in range(5))
        if not set(d) & {2, 3}:
            assert chance[p] == int(d == (1,) * 5 or d == (4,) * 5)
        # Floyd cycle search, without recording the trajectory.
        counted = [0, 0, 0]
        for order in permutations(range(5)):
            def lap(state):
                for i in order:
                    state = nxt[state, i]
                return state
            a, b = lap(d), lap(lap(d))
            while a != b:
                a, b = lap(a), lap(lap(b))
            if all(nxt[a, i] == a for i in range(5)):
                counted[0] += 1
            elif 2 in a or 3 in a:
                counted[2] += 1
            else:
                counted[1] += 1
        assert tuple(counted) == by_order[p]


if __name__ == '__main__':
    check_reach()
    check_assignments()
    check_five()
    print('OK')
