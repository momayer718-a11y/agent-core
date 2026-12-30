"""Exact finite-state continuation after the two upstream waits are equalized."""

from collections import namedtuple
from functools import cache, lru_cache
from itertools import product
from math import lcm

from crossings import STOP


Cycle = namedtuple("Cycle", "start transient period actions times C D E")
BIT = (4, 2, 1)


def memory(record):
    return (record >> 2 & 4) | (record >> 1 & 2) | (record & 1)


def solo(day, mask):
    """The upstream output enters C at t+1+r. Strip one base tick at each gate."""
    r, pc, pd, pe = day
    new = 0
    durations = []
    for bit, p in zip(BIT, (pc, pd, pe)):
        w = int(bool(mask & bit))
        q = int(r == p+w)
        new |= bit*q
        r = p + w + q
        durations.append(w+q+2)
    return new, durations


def transitions(day):
    table = [solo(day, w) for w in range(8)]
    out = []
    for a, b in product(range(8), repeat=2):
        u, v = table[a], table[b]
        delta = [y-x for x, y in zip(u[1], v[1])]
        change = sum(i for i, d in zip(BIT, delta) if d)
        out.append((8*u[0]+v[0], a ^ b, change, *delta))
    return out


transitions = cache(transitions)


def calendar(case, recurring):
    size = len(case.b)
    duration = lcm(20, size) if recurring else size
    schedule = []
    erase = False
    for n in range(STOP, STOP+duration):
        j = n % size
        r = 1
        if recurring and n % 20 == case.h:
            r = 2 if case.b[j] == "0" else 0
            erase |= case.b[j] == case.c[j]
        schedule.append(transitions((r, int(case.c[j]), int(case.d[j]), int(case.e[j]))))
    return schedule, erase


calendar = lru_cache(maxsize=8)(calendar)


def orbit(case, recurring, pair):
    """The period includes the forcing phase, even when a shorter output repeats."""
    days, erase = calendar(case, recurring)
    period = len(days)
    start = (pair >> 3) ^ (pair & 7)
    seen = {}
    path = []
    for step in range(period*64+1):
        marker = (step % period, pair)
        if marker in seen:
            first = seen[marker]
            choices = times = dc = dd = de = 0
            for _, changed, payment, c, d, e in path[first:]:
                choices |= changed
                times |= payment
                dc += c
                dd += d
                de += e
            if bool(choices & 4) != (bool(start & 4) and not erase):
                raise ValueError("C persistence prediction failed")
            return Cycle(start, first, step-first, choices, times, dc, dd, de)
        if step == period*64:
            break
        seen[marker] = step
        move = days[marker[0]][pair]
        path.append(move)
        pair = move[0]
    raise ValueError("unresolved finite orbit")


orbit = lru_cache(maxsize=24)(orbit)


def pair_codes(k, other):
    return memory(k[-1])*8 + memory(other[-1])


def properties(cycle):
    delta = sum(cycle[-3:])
    return dict(n=1, initial=bool(cycle.start), active=bool(cycle.actions),
                coalesced=bool(cycle.start and not cycle.actions),
                different_cost=bool(cycle.times),
                hidden=bool(cycle.actions and not cycle.times),
                live_C=bool(cycle.actions & 4), live_D=bool(cycle.actions & 2),
                live_E=bool(cycle.actions & 1),
                erased_C=bool(cycle.start & 4 and not cycle.actions & 4),
                start_C=bool(cycle.start & 4), down_only=0 < cycle.actions < 4,
                after_C=bool(cycle.start & 4 and 0 < cycle.actions < 4),
                hidden_C=bool(cycle.actions & 4 and not cycle.times & 4),
                hidden_D=bool(cycle.actions & 2 and not cycle.times & 2),
                hidden_E=bool(cycle.actions & 1 and not cycle.times & 1),
                shifted_equal=bool(cycle.times and delta == 0),
                slower=delta > 0, faster=delta < 0,
                C_up=cycle.C > 0, D_up=cycle.D > 0, E_up=cycle.E > 0,
                all_up=min(cycle[-3:]) > 0)
