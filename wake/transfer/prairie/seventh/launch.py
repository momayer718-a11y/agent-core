"""First finite test. Run as a script to write launch.csv."""
import csv
from collections import Counter
from fractions import Fraction as Q
from time import process_time

A = Q(81, 100)
K = Q(19, 20)
R = Q(3, 8)
ZERO = Q(0)


def phase(x):
    return x - (x + Q(1, 2)) // 1


def pulse(x):
    q = phase(x)
    if abs(q) <= R:
        return -K*q
    return 3*K*(q - (Q(1, 2) if q > 0 else -Q(1, 2)))


def catch(s, g, field=True):
    """First pulse number, position, scaled velocity just before that pulse."""
    x = ZERO
    direction = 1 if g > 0 else -1
    for i in range(1, 9):
        if direction*(x+s-g) >= 0:
            r = 1 - (g-x)/(10*s)
            assert Q(9, 10) <= r < 1
            return i, g+Q(5, 3)*s*(r-A/r), Q(19, 60)*s*A/r
        x += s
        s = Q(9, 10)*s + (Q(60, 19)*pulse(x) if field else 0)
    return None


def finite(s, g, field=True):
    sign = 1 if g > 0 else -1
    hit = catch(s, g, field)
    if hit is None:
        return 'miss', 0, 0, None, None, None, None, None
    n, x, u = hit
    info = n, sign*x, sign*u
    before, steps = [], []
    for j in range(1, 33):
        kick = pulse(x) if field else 0
        if sign*kick < 0:
            return 'split', j, *info, None, None, None
        w = u + kick
        if j >= 25:
            before.append(sign*u)
            steps.append(sign*w)
        x, u = x+w, A*w
    lo, hi, speed = min(steps), max(steps), min(before)
    outcome = ('slow' if speed < Q(1, 2) else
               'off' if lo < K or hi > 2-K else 'pass')
    return outcome, 0, *info, speed, lo, hi


HEADER = ('s8', 'g16', 'result', 'first_split', 'catch_by', 'first_x',
          'first_u', 'tail_min_u', 'tail_min_step', 'tail_max_step',
          'no_passage', 'no_field', 'mirror', 'pull_B_opens')


def rows():
    for i in range(1, 33):
        for j in range(1, 49):
            s, g = Q(i, 8), Q(j, 16)
            base = finite(s, g)
            quiet = finite(ZERO, g)
            dark = finite(s, g, False)
            reflected = finite(-s, -g)
            assert reflected == base
            assert quiet[0] == 'miss' and dark[0] != 'pass'
            opens = ''
            if base[0] == 'pass':
                # d²(gap)/dt² in units lambda/eta after removal.
                opens = int((Q(11, 8)-Q(9, 8))*base[5] > 0)
                assert opens
            tail = ('' if z is None else f'{float(z):.10f}' for z in base[3:])
            yield (i, j, *base[:3], *tail, quiet[0], dark[0], reflected[0], opens)


if __name__ == '__main__':
    start = process_time()
    data = list(rows())
    with open('launch.csv', 'w', newline='', encoding='utf-8') as out:
        csv.writer(out, lineterminator='\n').writerows([HEADER, *data])
    print(Counter(r[2] for r in data), Counter(r[2] for r in data if r[0] <= 8))
    print('CPU', process_time()-start)
