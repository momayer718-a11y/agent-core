"""Synchronous ring traffic. A bit at i is one bead in cell i."""
from functools import lru_cache
from pathlib import Path
import csv
import io
import sys

START = sum(1 << j for j in range(0, 14, 2))
PRESS = sum(1 << j for j in (8, 9, 10))
BED = 0b11100
LIMIT = 100_000


def starts(m):
    """All non-empty labelled masks with a gap of at least two, in order."""
    def line(n):
        if n <= 0:
            yield 0
            return
        yield from line(n - 1)
        for x in line(n - 2):
            yield x | (1 << (n - 1))
    for c in line(m):
        if c and not (c & 1 and c >> (m - 1)):
            yield c


def movable(x, n):
    return x & ~((x >> 1) | ((x & 1) << (n - 1)))


def move(x, picks, n):
    return (x ^ picks) | ((picks << 1) & ((1 << n) - 1)) | (picks >> (n - 1))


@lru_cache(maxsize=1024)
def upper(a, b, enabled):
    picks = movable(a, 14)
    use = int(b == 0 and (picks & 1) and enabled and a & PRESS == PRESS)
    if b == 1 or (b == 0 and not use):
        picks &= ~1
    return (move(a, picks, 14), b if use else (b + 1) % 6,
            use, picks & 1, int(b == 0 and not use))


@lru_cache(maxsize=65536)
def lower(c, m, sweep):
    picks = movable(c, m)
    wait = (picks & 1) if sweep else 0
    picks -= wait
    return move(c, picks, m), picks & 1, wait


def csv_text(header, rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator='\n')
    writer.writerow(header.split())
    writer.writerows(rows)
    return out.getvalue()


def save(make):
    if len(sys.argv) != 2:
        raise SystemExit('Provide a new output directory')
    target = Path(sys.argv[1])
    target.mkdir()
    for name, body in make().items():
        with (target / name).open('x', encoding='utf-8', newline='') as f:
            f.write(body)
        print(name, len(body.encode('utf-8')))
