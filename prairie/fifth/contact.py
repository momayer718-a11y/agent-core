"""Shared ground for two archived processes. Standalone, integer only, Python 3.14."""
import csv
from io import StringIO
from functools import lru_cache
from pathlib import Path
from random import Random
import sys

ROOT = Path(__file__).resolve().parent


@lru_cache(None)
def geometry(n):
    row = (1 << n) - 1
    full = (1 << (n*n)) - 1
    first = full // row
    return row, full, first, full ^ first, n*n-n


def start(n, density, seed):
    per = round((n*n//2)*(density/100))
    order = Random(seed).sample(range(n*n), per*2)
    return tuple(sum(1 << i for i in group) for group in (order[:per], order[per:]))


def rotate(row, n, amount):
    k = amount % n
    return ((row << k) | (row >> (n-k))) & ((1 << n)-1)


def demand(n, lamps):
    left = rotate(lamps, n, 1)
    right = rotate(lamps, n, -1)
    # A lit lamp must go out if the left neighbour is on.
    # An unlit lamp turns on when both neighbours are dark.
    return (lamps & left) | (~(lamps | left | right) & ((1 << n)-1))


def move(n, east, south, blocked):
    row, full, first, rest, shift = geometry(n)
    a = ((east << 1 & rest) | ((east >> (n-1)) & first)) & ~(east | south | blocked)
    east ^= a | ((a & rest) >> 1) | ((a & first) << (n-1))
    b = (((south << n) & full) | (south >> shift)) & ~(east | south | blocked)
    south ^= b | (b >> n) | ((b << shift) & full)
    return east, south, a.bit_count() + b.bit_count()


def run(n, initial, duration, window, arm, *, tape=None, lights=0, observe=None):
    """'shift' gates are a translated fixed recording. Its lamp score is undefined."""
    assert arm in ('apart', 'cars', 'lights', 'both', 'shift')
    east, south = initial
    flip = []
    need = demand(n, lights)
    first_ok = -1 if need else 0
    moves = 0
    count = 0
    for t in range(duration):
        if arm == 'shift':
            gate = rotate(tape[t], n, n//2)
            changing = gate
        else:
            changing = need & ~(east | south) if arm in ('cars', 'both') else need
            if changing:
                lights ^= changing
                need = demand(n, lights)
                if not need and first_ok < 0:
                    first_ok = t+1
            gate = changing if arm in ('both', 'lights') else 0
        flip.append(changing)
        if observe is not None:
            observe(t, east, south, changing, gate, lights)
        east, south, moved = move(n, east, south, gate)
        count += changing.bit_count()
        if t >= duration-window:
            moves += moved
    assert not (east & south)
    assert east.bit_count() == initial[0].bit_count() and south.bit_count() == initial[1].bit_count()
    assert (first_ok >= 0) == (not need)
    if arm == 'shift':
        first_ok, lights = '', ''
    return (first_ok, moves, count, lights), flip


def table(header, rows):
    f = StringIO()
    w = csv.writer(f, lineterminator='\n')
    w.writerow(header.split())
    w.writerows(rows)
    return f.getvalue().encode()


def generate():
    for offset in range(1024):
        seed = 75000+offset
        d = (36, 42, 48, 54)[offset//256]
        initial = start(16, d, seed)
        cars = sum(x.bit_count() for x in initial)
        result = {}
        trace = None
        for arm in ('apart', 'cars', 'lights', 'both', 'shift'):
            fields, v = run(16, initial, 1280, 128, arm, tape=trace)
            if arm == 'both':
                trace = v
            result[arm] = fields
            yield (seed, d, arm, cars, *fields, int(fields[1] >= 32*cars))
        assert result['apart'][1] == result['cars'][1]
        assert result['apart'][0] == result['lights'][0] == -1
        assert result['both'][2] == result['shift'][2]


def emit(filename, content):
    dest = ROOT / filename
    if sys.argv[1:] == ['--write']:
        with dest.open('xb') as f:
            f.write(content)
    elif sys.argv[1:]:
        raise SystemExit('Use no argument to verify or --write in an empty data directory.')
    if content != dest.read_bytes():
        raise ValueError('mismatch: '+filename)
    print(filename, len(content.splitlines())-1, 'records')


if __name__ == '__main__':
    emit('contact.csv', table('seed density arm cars settled moves flips final_lamps flowing', generate()))
