"""Trace arrival events. Output times are target times, two ticks after light."""
import json
from collections import defaultdict


def run(hits, end):
    arrivals = defaultdict(set)
    lit = []
    for tick in range(min(hits), end - 1):
        if tick in hits:
            for d in range(3, 17):
                for k in (1, 2, 3):
                    arrivals[tick + k*d - 2].add((d, k))
        if tick >= -1:
            beams = [d for d in range(3, 17)
                     if all((d, k) in arrivals[tick] for k in (1, 2, 3))]
            if beams:
                lit.append([tick + 2, beams])
    return dict(hits=hits, end=end, lit=lit)


def records():
    for p in range(3, 17):
        for q in range(3, 17):
            if p == q:
                continue
            old = list(range(-5*p, 1, p))
            new = old + [k*q for k in range(1, 5)]
            yield dict(p=p, q=q, quiet=run(old, 2*p), change=run(new, 6*q),
                       surprise=run(new + [5*q+1], 6*q))


def encode(row):
    return json.dumps(row, separators=(',', ':')) + '\n'


if __name__ == '__main__':
    for row in records():
        print(encode(row), end='')
