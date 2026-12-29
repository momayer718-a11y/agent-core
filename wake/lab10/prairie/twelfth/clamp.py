"""Local mechanics, passive sites and plain text helpers. No scoring in the clamp."""
from collections import deque
from csv import writer
from io import StringIO
from itertools import product
from pathlib import Path


def motifs(lo, hi):
    for n in range(lo, hi + 1):
        for x in map(''.join, product('01', repeat=n)):
            if all(x != x[:p] * (n // p) for p in range(1, n) if n % p == 0):
                yield x


def signs(x):
    return tuple(2 * int(c) - 1 for c in x)


class Clamp:
    """One position, one shift register. No look-up of delay or ground truth."""
    def __init__(self, m):
        self.m = m
        self.i = 0
        self.links = deque()

    def pull(self, out, site):
        self.links.append(out)
        own = self.links[0]
        lift = abs(own + site) >= 2
        if not lift:
            self.i = (self.i + 1) % self.m
        if lift or self.i:
            self.links.popleft()
        return own, lift


class Ports:
    """A hidden wire and separate periodic sources. All directions are signed."""
    def __init__(self, x, j, d, sources):
        self.base = signs(x)
        self.j, self.d = j, d
        self.sources = tuple(signs(y) for y in sources)

    def read(self, tape, t, i):
        if i == self.j:
            h = t - self.d
            return tape[h] if h >= 0 else self.base[h % len(self.base)]
        y = self.sources[i]
        return y[t % len(y)]


def audit(ports, tape, when, limit):
    """Frozen outputs, apart from one sign. Done only after the trajectory."""
    changed = list(tape)
    changed[when] *= -1
    return [(i, dt) for dt in range(limit + 1) for i in range(len(ports.sources))
            if ports.read(tape, when+dt, i) != ports.read(changed, when+dt, i)]


def table(rows):
    buf = StringIO()
    writer(buf, lineterminator='\n').writerows(rows)
    return buf.getvalue().encode('utf8')


def save(bundle):
    for name, contents in bundle.items():
        with Path(name).open('xb') as out:
            out.write(contents)
