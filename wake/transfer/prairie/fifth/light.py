"""Generate the predeclared infinitesimal-load census. Run here to regenerate."""
import csv
from fractions import Fraction as Q
from itertools import permutations
from time import process_time


def strokes(order, dwell=1):
    for i, (a, b) in enumerate(zip((0,) + order, order + (0,))):
        yield (1 if a > b else -1), abs(a - b)
        yield 0, (6 if i == len(order) else dwell)


def glide(profile, accel):
    x = u = work = Q(0)
    for v, period in profile:
        dt = min(period, abs(v - u) / accel)
        end = u + (accel if v > u else -accel) * dt
        x += dt * (u + end) / 2 + (period - dt) * end
        work += v * (end - u)
        u = end
    assert u == 0
    return x, work


def evaluate(profile):
    a, wa = glide(profile, Q(1, 4))
    b, wb = glide(profile, Q(3, 4))
    score = min(abs(a), abs(b)) if a * b < 0 else Q(0)
    return a, b, wa, wb, score, int(score >= Q(1, 4))


def census():
    yield ['order', 'travel', 'extra', 'reverse_ok'] + [
        key + item for key in ('', 'off_', 'outback_')
        for item in ('slow', 'fast', 'work_s', 'work_f', 'margin', 'ok')]
    results = {p: evaluate(list(strokes(p))) for p in permutations(range(1, 7))}
    for p, record in results.items():
        d = sum(t for v, t in strokes(p) if v)
        lump = [(-1, d // 2), (0, 6), (1, d // 2), (0, 6)]
        yield [''.join(map(str, p)), d, d - 12, results[p[::-1]][-1],
               *record, *evaluate([(0, d+12)]), *evaluate(lump)]


def write(name, rows):
    with open(name, 'w', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows(rows)


if __name__ == '__main__':
    start = process_time()
    write('light.csv', census())
    print('CPU seconds', process_time() - start)
