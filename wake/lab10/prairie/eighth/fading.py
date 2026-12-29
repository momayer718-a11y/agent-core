"""A last slow step. No departure flag is passed to the mechanics."""
from collections import Counter
from itertools import combinations
from typing import NamedTuple

from single import render


class Flight(NamedTuple):
    path: tuple
    start: int
    first: int

    def length(self):
        return len(self.path)-self.start

    def cycle(self):
        return self.path[self.start:]

    def life(self):
        return -1 if self.length() else len(self.path)

    def slow(self):
        return sum(a == 1 for a, _ in self.path)

    def slow_cycle(self):
        return sum(a == 1 for a, _ in self.cycle())


def fly(n, d, state, off=0, sag=True):
    # a counts steps before permanent loss, including the last slow step.
    seen = {}
    path = []
    first = 0
    while state[0]:
        if state in seen:
            return Flight(tuple(path), seen[state], first)
        if len(path) == 100000:
            raise RuntimeError(("cutoff", n, d, path[0], off))
        seen[state] = len(path)
        path.append(state)
        a, lanes = state
        advance = 1 if sag and a == 1 else 2
        new = []
        recharge = False
        for j, (gap, b) in enumerate(lanes):
            g = (gap-advance-(b > 0)) % n
            b = max(0, b-1)
            if not g:
                recharge = True
                if not (off & (1 << j)):
                    b = d
            new.append((g, b))
        if recharge:
            first = first or len(path)
        state = (d+1 if recharge else a-1, tuple(new))
    return Flight(tuple(path), len(path), first)


def moving(cycle, j):
    return {lanes[j][1] > 0 for a, lanes in cycle} == {False, True}


def inhibit(n, d, s):
    return tuple(fly(n, d, s, mask).life() for mask in (1, 2, 3))


def omit(n, d, s, j):
    a, lanes = s
    return fly(n, d, (a, lanes[:j]+lanes[j+1:]))


FADE = ('n,d,x,y,first,end,period,slow,slow_cycle,'
        'off_x,off_y,off_both,roll,strict,target')
TRIAL = 'n,d,x,y,phase,a,gap_x,b_x,gap_y,b_y,off_x,off_y,off_both,drop_x,drop_y'


def cases():
    for n in range(6, 61, 2):
        for d in range(1, min(11, n//2)):
            for x, y in combinations(range(1, n, 2), 2):
                yield n, d, x, y


def sweep():
    starts, phases = [], []
    for n, d, x, y in cases():
        if len(starts) == 5000000:
            raise RuntimeError("denominator limit")
        s = (d+1, ((x, 0), (y, 0)))
        steady = fly(n, d, s, sag=False)
        early = fly(n, d, (d, s[1]), sag=False)
        if (steady.first or early.first or steady.life() != d+1
                or early.life() != d):
            raise AssertionError(("control", n, d, x, y))
        u = fly(n, d, s)
        initial = inhibit(n, d, s)
        roll = all(moving(u.cycle(), j) for j in range(2))
        strict = roll and min(initial) > 0
        for k, phase in enumerate(u.cycle()):
            a, (one, two) = phase
            cuts = inhibit(n, d, phase)
            drops = tuple(omit(n, d, phase, j).life() for j in range(2))
            phases.append((n, d, x, y, k, a, *one, *two, *cuts, *drops))
            strict = strict and min(cuts+drops) > 0
        target = (d % 2 == 0 and 4*d+4 < n <= 5*d and x == 2*d+1
                  and n-3*d <= y-x <= 2*d)
        starts.append((n, d, x, y, u.first, len(u.path), u.length(),
                       u.slow(), u.slow_cycle(), *initial,
                       int(roll), int(strict), int(target)))
    return starts, phases


if __name__ == '__main__':
    starts, phases = sweep()
    for name, table, header in [('fade', starts, FADE), ('trial', phases, TRIAL)]:
        with open(name+'.csv', 'w', encoding='utf-8', newline='') as f:
            f.write(render(table, header))
        print(name, len(table))
    print(Counter((bool(r[4]), bool(r[6]), bool(r[8]), r[7] == 1, *r[-3:])
                  for r in starts))
    print(Counter(tuple(x < 0 for x in r[-5:]) for r in phases))
    print('longest path', max(r[5] for r in starts))
