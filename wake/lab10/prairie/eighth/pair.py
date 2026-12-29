"""Labelled parallel lanes. No contact between the two beads."""
from collections import Counter
from itertools import combinations
from typing import NamedTuple

from single import render


class Result(NamedTuple):
    end: int
    cycle: tuple
    first: int
    last_mask: int

    def lifetime(self):
        return -1 if self.cycle else self.end


def run(n, d, state, off=0):
    # Bits 1,2 suppress new braking on the corresponding lanes.
    seen = {}
    path = []
    first = last = 0
    for t in range(100001):
        a, lanes = state
        if a == 0:
            return Result(t, (), first, last)
        if state in seen:
            return Result(t, tuple(path[seen[state]:]), first, last)
        if t == 100000:
            raise RuntimeError(("cutoff", n, d, path[0], off))
        seen[state] = t
        path.append(state)
        new = []
        hits = 0
        for j, (gap, wait) in enumerate(lanes):
            gap = (gap-1-(wait > 0)) % n
            wait = max(0, wait-1)
            if gap == 0:
                hits |= 1 << j
                if not (off & (1 << j)):
                    wait = d
            new.append((gap, wait))
        if hits:
            first = first or t+1
            last = hits
        state = (d if hits else a-1, tuple(new))


def tests(n, d, s):
    a, lanes = s
    cuts = [run(n, d, s, mask).lifetime() for mask in (1, 2, 3)]
    drops = [run(n, d, (a, (lanes[1-j],))).lifetime() for j in (0, 1)]
    return tuple(cuts + drops)


PAIR = 'n,d,x,y,first,end,period,off_x,off_y,off_both,roll,strict'
PHASE = 'n,d,x,y,phase,a,gap_x,b_x,gap_y,b_y,off_x,off_y,off_both,drop_x,drop_y'


def sweep():
    starts, phases = [], []
    for n in range(5, 41):
        for d in range(1, min(9, n)):
            if n % 2 == 0 and n <= 2*d:
                continue
            for x, y in combinations(range(1, n), 2):
                if len(starts) == 5000000:
                    raise RuntimeError("denominator limit")
                s = (d, ((x, 0), (y, 0)))
                u = run(n, d, s)
                cuts = [run(n, d, s, mask).lifetime() for mask in (1, 2, 3)]
                roll = all({b > 0 for _, lanes in u.cycle
                            for b in [lanes[j][1]]} == {False, True}
                           for j in (0, 1))
                strict = roll and min(cuts) > 0
                for k, phase in enumerate(u.cycle):
                    a, (left, right) = phase
                    outcomes = tests(n, d, phase)
                    phases.append((n, d, x, y, k, a, *left, *right, *outcomes))
                    strict = strict and min(outcomes) > 0
                starts.append((n, d, x, y, u.first, u.end, len(u.cycle),
                               *cuts, int(roll), int(strict)))
    return starts, phases


if __name__ == '__main__':
    starts, phases = sweep()
    for name, table, header in [('pair', starts, PAIR), ('phase', phases, PHASE)]:
        with open(name+'.csv', 'w', encoding='utf-8', newline='') as f:
            f.write(render(table, header))
        print(name, len(table))
    print(Counter((n > 2*d, bool(f), bool(p), a < 0, b < 0, c < 0, r, s)
                  for n, d, x, y, f, end, p, a, b, c, r, s in starts))
    print(Counter((r[0] > 2*r[1], *(x < 0 for x in r[-5:])) for r in phases))
    print('prediction errors', sum(
        bool(r[6]) != (x <= d and (n if n > 2*d else 2*n)-2*d <= y-x <= d)
        for r in starts for n, d, x, y in [r[:4]]))
