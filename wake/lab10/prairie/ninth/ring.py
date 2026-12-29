"""Relative positions at the end of each tick. All lanes are labelled."""
from itertools import combinations
from typing import NamedTuple


class Route(NamedTuple):
    path: tuple
    start: int

    @property
    def cycle(self):
        return self.path[self.start:]

    @property
    def period(self):
        return len(self.path)-self.start

    @property
    def life(self):
        return -1 if self.period else self.start


def coast(n, state):
    a, lanes = state
    speed = 3 if a > 1 else 2
    return a-1, tuple(((x+int(not b)-speed) % n, max(0, b-1)) for x, b in lanes)


def fire(d, incoming, no_drive=0, no_brake=0):
    a, lanes = incoming
    result = []
    for j, (x, b) in enumerate(lanes):
        if x == 0:
            if not (no_drive >> j) & 1:
                a = d+1
            if not (no_brake >> j) & 1:
                b = d
        result.append((x, b))
    return a, tuple(result)


def run(n, d, state, free=0):
    seen, path = {}, []
    while state[0]:
        if state in seen:
            return Route(tuple(path), seen[state])
        if len(path) >= 100000:
            raise RuntimeError(('censored', n, d, path[0], free))
        seen[state] = len(path)
        path.append(state)
        state = fire(d, coast(n, state), no_brake=free)
    return Route(tuple(path), len(path))


def bits(state):
    return sum(1 << j for j, (x, b) in enumerate(state[1]) if x == 0)


def participants(cycle):
    ids = 0
    for s in cycle:
        ids |= bits(s)
    return ids


def word(cycle):
    w = tuple(map(bits, cycle))
    if not w:
        return ()
    k = next(i for i in range(1, len(w)+1)
             if len(w) % i == 0 and w == w[:i]*(len(w)//i))
    w = w[:k]
    return min(w[i:]+w[:i] for i in range(k))


def compare(base, u):
    """0 loss, 1 same labelled orbit, 2 same contact word, 3 same cast,
    4 changed cast. Offset refers to base's post-encounter tick zero.
    """
    if not u.period:
        return 0, -1
    if u.cycle[0] in base.cycle:
        offset = (base.cycle.index(u.cycle[0])+base.start-u.start) % base.period
        return 1, offset
    if word(u.cycle) == word(base.cycle):
        return 2, -1
    if participants(u.cycle) == participants(base.cycle):
        return 3, -1
    return 4, -1


def drop(s, mask):
    return s[0], tuple(z for i, z in enumerate(s[1]) if not (mask >> i) & 1)


def old_states(n, d, count):
    # Every even gap is eventually met at constant top speed. No odd gap is.
    states = set()
    initial = 0
    for evens in combinations(range(2, n, 2), count):
        u = run(n, d, (d+1, tuple((x, 0) for x in evens)))
        if not u.period or any(a == 1 for a, _ in u.path):
            continue
        if not all({b[j][1] > 0 for _, b in u.cycle} == {False, True}
                   for j in range(count)):
            continue
        initial += 1
        states.update((a, tuple(sorted(lanes))) for a, lanes in u.cycle)
    return initial, sorted(states)


def render(header, rows):
    return header+'\n'+''.join(','.join(map(str, r))+'\n' for r in rows)


def write(tables):
    from pathlib import Path
    for name, header, rows in tables:
        print(name, len(rows), flush=True)
        Path(name+'.csv').write_bytes(render(header, rows).encode('ascii'))
