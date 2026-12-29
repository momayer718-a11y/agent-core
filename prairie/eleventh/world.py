"""Two fixed boards. No site or event is designated as successful by the dynamics."""
import csv
from functools import lru_cache
from io import StringIO
from pathlib import Path
from random import Random
ROOT = Path(__file__).resolve().parent
CAP = 32768


def table(file, fields, rows, write=False):
    out = StringIO()
    w = csv.writer(out, lineterminator='\n')
    w.writerow(fields.split())
    for x in rows:
        assert len(x) == len(fields.split()), (fields, x)
        w.writerow(x)
    data = out.getvalue().encode()
    if write:
        (ROOT / file).write_bytes(data)
    else:
        assert (ROOT / file).read_bytes() == data, file


def read(file):
    with (ROOT / file).open() as f:
        yield from csv.DictReader(f)


def board(seed):
    g = Random(seed)
    masks = g.getrandbits(36), g.getrandbits(36)
    return masks, g.sample(range(144**2), 8)


@lru_cache(maxsize=288)
def move(p, mirror):
    cell, d = divmod(p, 4)
    v, u = divmod(cell, 6)
    h = d ^ (1 if mirror else 3)
    y = (v + (h == 1) - (h == 3)) % 6
    x = (u + (h == 0) - (h == 2)) % 6
    return (y*6+x)*4+h, (u if h == 0 else x) if y == v == 0 else -1


def build(seed, draw, life):
    (m, n), starts = board(seed)
    origin = (*divmod(starts[draw], 144), 0, (0,)*6)
    def step(s, mute=-1, skip=-1):
        # mute masks the steering effect, skip catches every deposit on one edge.
        a, b, h, q = s
        focus = (h+3) % 6 if q[h] and h != mute else -1
        i, j = a//4, b//4
        x, e = move(a, ((m >> i) & 1) ^ (i == focus))
        y, f = move(b, ((n >> j) & 1) ^ (j == focus))
        r = [t - bool(t) for t in q]
        if e != skip and e >= 0:
            r[e] = life
        if f != skip and f >= 0:
            r[f] = life
        return (x, y, (h+1) % 6, tuple(r)), (e, f)
    return origin, step


def reads(s, edge):
    a, b, h, q = s
    return bool(h == edge and q[h] and (h+3) % 6 in (a//4, b//4))


def walk(s, step, mute=-1, end=-1):
    seen = {}
    states = []
    while s not in seen:
        if len(states) == CAP:
            return states, []
        seen[s] = len(states)
        states.append(s)
        s = step(s, mute)[0]
        if end >= 0 and not s[3][end]:
            return states+[s], []
    j = seen[s]
    return states[:j], states[j:]


def drop(path, edge):
    front, cycle = path
    for n, s in enumerate(front+cycle):
        if not s[3][edge]:
            return n
    return -1 if cycle else -2


def depends(step, ring, source, destination):
    ds = [drop(walk(s, step, source, destination), destination)
          for s in ring if reads(s, source)]
    if -2 in ds:
        return -2
    return int(bool(ds) and min(ds) > 0)


def event(s, step, t, d, w):
    # X[j] is the position before step j. The miss occurs at j = 0.
    x = [s]
    for j in range(w+1):
        v, pens = step(x[-1], skip=t if j == 0 else -1)
        assert v[3][t] > 0 if j < d or j == w else v[3][t] == 0
        x.append(v)
    return x


def helpers(step, x, t, d, w):
    for b in range(6):
        if b == t or not x[w][3][b] or not x[w+1][3][b]:
            continue
        j = w
        while j and x[j][3][b]:
            j -= 1
        if j < d or x[j][3][b]:
            continue
        assert x[j+1][3][b]
        v = x[j+1]
        for n in range(j+1, w+1):
            v = step(v, mute=b)[0]
            if v[3][t]:
                break
        yield b, j, -1 if not v[3][t] else n


def return_paths(step, x, t, life):
    # Three interventions. The first contact is X[w] -> X[w+1].
    on = x[-1]
    off = step(x[-2], skip=t)[0]
    assert on[3][t] == life and not off[3][t]
    screen, lost = on, off
    hit = -1
    for delta in range(1, life+1):
        assert screen[:3] == lost[:3]
        assert all(screen[3][b] == lost[3][b] for b in range(6) if b != t)
        if hit < 0 and reads(screen, t):
            hit = delta
        screen = step(screen, mute=t)[0]
        lost = step(lost)[0]
        if screen == lost:
            break
    assert screen == lost
    base, fail = walk(on, step), walk(off, step)
    if hit < 0:
        single = base
    else:
        v = on
        pre = []
        for k in range(1, hit+1):
            pre.append(v)
            v = step(v, mute=t if k == hit else -1)[0]
        f, c = walk(v, step)
        single = pre+f, c
        if len(pre+f)+len(c) > CAP:
            single = (pre+f+c)[:CAP], []
    return hit, delta, base, fail, single


def compare(r, f):
    if -2 in (r, f):
        return '?'
    if r == -1:
        return 'both' if f == -1 else 'saved'
    if f == -1:
        return 'lost'
    return 'longer' if r > f else 'sooner' if r < f else 'tie'


def outcome(step, t, b, paths):
    hit, delta, base, fail, single = paths
    a, r, f, m = drop(base, t), drop(base, b), drop(fail, b), drop(single, b)
    ab = ba = -1
    if a == -1 and r == -1:
        ab = depends(step, base[1], t, b)
        ba = depends(step, base[1], b, t)
    assert hit >= 1 or (r == f == m or -2 in (r, f, m))
    return hit, delta, a, r, f, m, compare(r, f), ab, ba


FIELDS = 'first_read shadow_end a_on b_on b_off b_one effect ab ba'
