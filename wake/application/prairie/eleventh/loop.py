"""Trays on a ring. Bit i is place i. A stroke only resets its own spring."""
from dataclasses import dataclass
import json

LIMIT = 200_000
LABELS = ('live', 'unprimed', 'stopped', 'isolated', 'neighbor', 'replay',
          'idle', 'removeA', 'removeB', 'clip', 'restore')


def queue(n, k):
    return 1 | (((1 << (k-1))-1) << (n-k+1)), 0, 0


def moves(n, x, lane, block=False):
    occupied = (x >> 1) | ((x & 1) << (n-1))
    go = x & ~occupied
    if not lane:
        go &= ~1
    if block:
        go &= ~2
    return go


def shift(n, x, go):
    return (x ^ go) | ((go << 1) & ((1 << n)-1)) | (go >> (n-1))


def max_gap(bits):
    t = [j for j, hit in enumerate(bits) if hit]
    return max((b-a for a, b in zip(t, t[1:]+[t[0]+len(bits)])), default=0) if t else 0


@dataclass
class Trace:
    states: list
    actions: list
    strokes: list
    start: int
    fixed: bool

    def summary(self, n):
        t = self.start
        s, g, p = self.states[t:], self.actions[t:], self.strokes[t:]
        hits = [sum((x >> i) & 1 for x in g) for i in range(n)]
        if len(set(hits)) != 1:
            raise ValueError('unbalanced cycle')
        return (t, len(s), hits[0], hits[1], sum(p), max_gap(p),
                sum(a > 0 for _, a, _ in s), sum(b > 0 for _, _, b in s),
                0 if self.fixed else hits[0], 0,
                sum((x >> 1) & 1 for x in self.actions[:t]),
                sum(self.strokes[:t]))


def trace(n, d, h, state, *, rod='A', block=False, fixed=False, removed='',
          replay=None):
    # The replay index is an auxiliary state only in the forced control.
    seen = {}
    states, actions, strokes = [], [], []
    ix = 0
    while (state, ix) not in seen:
        if len(seen) >= LIMIT:
            return None
        seen[state, ix] = len(seen)
        states.append(state)
        x, a, b = state
        go = moves(n, x, fixed or (removed != 'A' and a), block)
        local = (go >> (d-1)) & 1
        if replay is not None:
            hit = replay.strokes[ix]
            ix += 1
            if ix == len(replay.strokes):
                ix = replay.start
        else:
            hit = local
        actions.append(go)
        strokes.append(hit)
        a = h if hit and rod == 'A' else max(0, a-1)
        b = h if hit and rod == 'B' else max(0, b-1)
        state = shift(n, x, go), a, b
    return Trace(states, actions, strokes, seen[state, ix], fixed)


def begin(n, k):
    initial = queue(n, k)
    first = moves(n, initial[0], True)
    if first != 1 or first != moves(n, initial[0], True, True):
        raise ValueError('first tick')
    return initial, (shift(n, initial[0], first), 0, 0)


def variants(n, k, d, h):
    initial, post = begin(n, k)
    def go(x=post, **options):
        return trace(n, d, h, x, **options)
    live = go()
    if live is None:
        return None
    on_cycle = live.states[live.start]
    group = (live, go(initial), go(block=True), go(rod=''), go(rod='B'),
             go(rod='B', replay=live), go(fixed=True),
             go(on_cycle, removed='A'), go(on_cycle, removed='B'),
             go(on_cycle, rod=''), go(on_cycle, fixed=True))
    if any(v is None for v in group):
        return None
    if any(v.actions[0] & 2 != 2 for v in (group[0], *group[3:7])):
        raise ValueError('unloading')
    if any(v & 2 for v in group[2].actions) or any(group[2].strokes):
        raise ValueError('blocked downstream')
    if any(group[1].actions):
        raise ValueError('spontaneous start')
    # A replay on B must produce the very same entire spring history.
    for j, state in enumerate(group[5].states):
        t = j if j < live.start else live.start+(j-live.start) % (len(live.states)-live.start)
        if state[2] != live.states[t][1]:
            raise ValueError('wrong spring replay')
    return tuple(v.summary(n) for v in group)


def survey():
    for n in range(8, 25):
        catalog, codes = [], {}
        def encode(r):
            if r not in codes:
                codes[r] = len(catalog)
                catalog.append(r)
            return codes[r]
        groups = []
        for k in range(2, n//2+1):
            for d in range(4, n-k+2):
                rows = []
                for h in range(1, n+1):
                    result = variants(n, k, d, h)
                    rows.append([encode(r) for r in result] if result else None)
                groups.append([k, d, rows])
        yield dict(n=n, labels=LABELS, catalog=catalog, groups=groups)


if __name__ == '__main__':
    for record in survey():
        print(json.dumps(record, separators=(',', ':')))
