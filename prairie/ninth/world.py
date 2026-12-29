"""Six by six mirrors, an expiring film, and one actual scan per tick."""
import csv
from io import StringIO
from pathlib import Path
from random import Random
from functools import lru_cache
import sys

ROOT = Path(__file__).resolve().parent
CAP = 32768
ZERO = (0,)*6


def table(name, header, records):
    records = list(records)
    buf = StringIO()
    csv.writer(buf, lineterminator='\n').writerows([header.split(), *records])
    blob = buf.getvalue().encode()
    out = ROOT/name
    if sys.argv[1:] == ['--write']:
        with out.open('xb') as f:
            f.write(blob)
    elif sys.argv[1:]:
        raise ValueError('Compare without arguments. Use --write only in a fresh directory.')
    if out.read_bytes() != blob:
        raise ValueError(name)
    print(name, len(records), 'rows', len(blob), 'bytes', flush=True)


def read(name):
    with (ROOT/name).open() as fp:
        yield from csv.DictReader(fp)


def masks(seed):
    rng = Random(seed)
    a = rng.getrandbits(36)
    rng.randrange(144)
    return a, rng.getrandbits(36)


@lru_cache(maxsize=64)
def road(mask):
    turns = []
    for z in range(144):
        cell, prev = divmod(z, 4)
        r, c = divmod(cell, 6)
        face = prev ^ (1 if (mask >> cell) & 1 else 3)
        row = (r + (0, 1, 0, -1)[face]) % 6
        col = (c + (1, 0, -1, 0)[face]) % 6
        edge = -1 if r or row else (c if face == 0 else col)
        turns.append(((row*6 + col)*4 + face, edge))
    return tuple(turns)


def update(q, life, i=-1, j=-1):
    return tuple(life if k == i or k == j else max(0, v-1) for k, v in enumerate(q))


def hit(s):
    x, z, q = s
    return q[x] > 0 and z//4 == (x+3)%6


def advance(b, life, s, permit=True, skip=-1, heavy=-1):
    x, z, q = s
    flipped = permit and hit(s)
    nz, k = road(~b if flipped else b)[z]
    laid = k if k != skip else -1
    return ((x+1)%6, nz, update(q, life, laid, heavy)), laid, flipped


def canonical(seq):
    i = seq.index(min(seq))
    return tuple(seq[i:]+seq[:i])


def walk(b, life, target, s, mute=False, schedule=()):
    """A schedule is an optional permission mask. Release on actual target deposition."""
    states, seen = [], {}
    for t in range(CAP+1):
        key = s, (t % len(schedule) if schedule else -1)
        if key in seen:
            return states[:seen[key]], states[seen[key]:]
        if t == CAP:
            break
        seen[key] = t
        states.append(s)
        permit = not (mute and s[0] == target) and (not schedule or schedule[key[1]])
        s, k, _ = advance(b, life, s, permit)
        if k == target:
            schedule = ()
    return states, ()


def classify(b, life, target, ring):
    """N dry, I intermittent, W wet but silent, D dispensable, R mutual, ? censored."""
    if not ring:
        return '?', -1
    wet = [bool(s[2][target]) for s in ring]
    if not all(wet):
        return ('I' if any(wet) else 'N'), -1
    hits = [s for s in ring if s[0] == target and hit(s)]
    if not hits:
        return 'W', -1
    repeated = True
    for s in hits:
        pre, tail = walk(b, life, target, s, mute=True)
        if not tail:
            return '?', -1
        if all(i[2][target] for i in pre+tail):
            return 'D', -1
        repeated &= any(not i[2][target] for i in tail)
    return 'R', int(repeated)


def moves(seq):
    return [(a[1]//4, b[1]//4) for a, b in zip(seq, seq[1:])]


def after_contact(a, b, life, heavy, light, ticks, target):
    s = (0, light, ZERO)
    for t in range(ticks):
        assert hit(s) == (t+1 == ticks)
        if s[0] == target:
            assert bool(s[2][target]) == hit(s)
        heavy, k = road(a)[heavy]
        s, _, _ = advance(b, life, s, heavy=k)
    assert (s[0]-1)%6 == target
    return s
