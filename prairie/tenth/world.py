"""Mirror board from stage nine. State is sampled just before a step."""
import csv
from io import StringIO
from pathlib import Path
from random import Random
from functools import lru_cache

ROOT = Path(__file__).resolve().parent
LIMIT = 32768


def read(name, where=ROOT):
    with (where / name).open(encoding="utf-8") as stream:
        yield from csv.DictReader(stream)


def emit(name, header, records, write=False):
    rows = list(records)
    buf = StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerows([header.split(), *rows])
    raw = buf.getvalue().encode()
    if write:
        with (ROOT / name).open("xb") as out:
            out.write(raw)
    if (ROOT / name).read_bytes() != raw:
        raise ValueError(name)
    print(name, len(rows), "rows", len(raw), "bytes", flush=True)


def boards(seed):
    rng = Random(seed)
    early = rng.getrandbits(36)
    rng.randrange(144)
    return early, rng.getrandbits(36)


@lru_cache(maxsize=None)
def move(pose, mirror):
    tile, direction = divmod(pose, 4)
    r, c = divmod(tile, 6)
    direction ^= 1 if mirror else 3
    y = (r + (0, 1, 0, -1)[direction]) % 6
    x = (c + (1, 0, -1, 0)[direction]) % 6
    edge = (c if direction == 0 else x) if r == y == 0 else -1
    return 4*(6*y + x) + direction, edge


def hit(state):
    rod, pose, coats, _ = state
    return pose // 4 == (rod+3) % 6 and coats[rod] > 0


def step(state, life, skip=-1, silent=-1, other=-1):
    rod, pose, coats, board = state
    bit = (board >> (pose//4)) & 1
    tapped = rod != silent and hit(state)
    dest, edge = move(pose, bit ^ tapped)
    if edge == skip:
        edge = -1
    after = tuple(life if i == edge or i == other else max(0, v-1)
                  for i, v in enumerate(coats))
    return ((rod+1) % 6, dest, after, board), edge


def follow(initial, life, silent=-1, transition=step):
    seq, seen = [], {}
    s = initial
    while s not in seen:
        if len(seq) == LIMIT:
            return seq, []
        seen[s] = len(seq)
        seq.append(s)
        s = transition(s, life, silent=silent)[0]
    i = seen[s]
    return seq[:i], seq[i:]


def canonical(seq):
    i = seq.index(min(seq))
    return seq[i:] + seq[:i]


def mutual(ring, life, target, transition=step):
    if not ring:
        return '?'
    wet = [s[2][target] for s in ring]
    if min(wet) == 0:
        return 'I' if max(wet) else 'N'
    taps = [s for s in ring if s[0] == target and hit(s)]
    if not taps:
        return 'W'
    for s in taps:
        front, cycle = follow(s, life, target, transition)
        if not cycle:
            return '?'
        if all(v[2][target] for v in front+cycle):
            return 'D'
    return 'R'


def contact(seed, life, early, late, n, target, transition=step):
    a, b = boards(seed)
    s = (0, late, (0,)*6, b)
    states = []
    for t in range(n):
        states.append(s)
        assert hit(s) == (t == n-1)
        if s[0] == target:
            assert bool(s[2][target]) == hit(s)
        early, other = move(early, (a >> (early//4)) & 1)
        s, _ = transition(s, life, other=other)
    assert states[-1][0] == target
    return states, s


def fault(start, life, target, transition=step):
    assert transition(start, life)[1] == target
    initial, _ = transition(start, life, skip=target)
    front, ring = follow(initial, life, transition=transition)
    code = mutual(ring, life, target, transition)
    seq = front + ring + ring[:1]
    dry = [i for i, s in enumerate(seq) if not s[2][target]]
    first = dry[0] if dry else -1
    wet = next((t for t, s in enumerate(seq) if first >= 0 and t > first
                and s[2][target] > 0), -1)
    stable = (dry[-1]+1 if dry else 0) if code == 'R' else -1
    return (code, first, wet, stable), front, ring


def arcs(seq):
    return [(s[1]//4, t[1]//4) for s, t in zip(seq, seq[1:])]


def score(old, new):
    if new[0] == '?':
        return 'unknown'
    if new[0] != 'R':
        return 'lost'
    if new[-1] == 0:
        return 'held'
    return 'faster' if new[-1] < old[-1] else 'slower' if new[-1] > old[-1] else 'equal'
