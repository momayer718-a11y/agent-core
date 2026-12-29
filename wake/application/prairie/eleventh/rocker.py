"""Two parallel spans share an unlabelled return stroke.
A fixed priority breaks ties at the entrance. The first prop is not in state.
"""
from dataclasses import dataclass
import json

LIMIT = 200_000


def launch(n, k, board, duration=0):
    # Initial movers = just the leading tray. Only this transit can be retimed.
    if board not in (1, 2):
        raise ValueError('prop')
    length = duration or board
    waiting = ((1 << (k-1))-1) << (n-k+1)
    return (waiting | (2 if length == 1 else 0), int(length == 2), 0, 0, 0)


@dataclass
class Run:
    states: list
    log: list
    start: int

    def describe(self):
        tail = self.log[self.start:]
        a = sum(gate == 1 for gate, _, _, _ in tail)
        b = sum(gate == 2 for gate, _, _, _ in tail)
        work = sum(job for _, _, job, _ in tail)
        if work != a+b:
            raise ValueError('unequal steady throughput')
        return (self.start, len(tail), work, a, b,
                sum(p == 1 for _, p, _, _ in tail),
                sum(p == 2 for _, p, _, _ in tail),
                sum(s[2] > 0 for s in self.states[self.start:]),
                sum(s[3] > 0 for s in self.states[self.start:]))


def classify(x):
    if x is None:
        return '?'
    _, length, done, a, b, p, q, u, v = x
    if not done:
        return '-'
    if a and b:
        return 'M'
    if a:
        return 'A' if p and not q and u == length and v == 0 else 'a'
    return 'B' if q and not p and v == length and u == 0 else 'b'


def run(n, d, h, r, initial, priority=1, reverse=False, exclude=0,
        barrier=False, uncoupled=False, replay=None):
    mask = (1 << n)-1
    seen, states, actions = {}, [], []
    t, state = 0, initial
    while (state, t) not in seen:
        if len(seen) == LIMIT:
            return None
        seen[state, t] = len(states)
        states.append(state)
        x, pending, a, b, arm = state
        free = x & ~((x >> 1) | ((x & 1) << (n-1)))
        other = free & (~3 if barrier else ~1)
        gate = 0
        if free & 1 and not pending:
            left = a and exclude != 1
            right = b and exclude != 2
            if left and right:
                gate = priority
            elif left:
                gate = 1
            elif right:
                gate = 2
        load = other >> (n-1)
        press = 0
        if replay is not None:
            ref = replay.log[t][1]
            press = 3-ref if ref else 0
            t += 1
            if t == len(replay.log):
                t = replay.start
        elif not uncoupled and other & (1 << (d-1)):
            press = 1 if bool(arm) != reverse else 2
        actions.append((gate, press, (other >> 1) & 1, load))
        y = (x ^ other) | ((other << 1) & mask) | load
        if gate:
            y ^= 1
        if pending or gate == 1:
            y |= 2
        state = (y, int(gate == 2), h if press == 1 else max(0, a-1),
                 h if press == 2 else max(0, b-1), r if load else max(0, arm-1))
    return Run(states, actions, seen[state, t])


def strict_controls(n, d, h, r, original, board, save):
    begin = original.states[0]
    blocked = run(n, d, h, r, begin, barrier=True)
    isolated = run(n, d, h, r, begin, uncoupled=True)
    opposite = run(n, d, h, r, begin, replay=original)
    if blocked and (any(a[2] for a in blocked.log) or any(a[1] for a in blocked.log)):
        raise ValueError('false delivery')
    if opposite:
        for j, (_, _, a, b, _) in enumerate(opposite.states):
            i = original.start
            z = j if j < i else i+(j-i) % (len(original.log)-i)
            if (b, a) != original.states[z][2:4]:
                raise ValueError('unequal replays')
    after = []
    for excluded in (board, 3-board):
        after.append([save(run(n, d, h, r, s, exclude=excluded))
                      for s in original.states[original.start:]])
    return [save(blocked), save(isolated), save(opposite), *after]


def survey():
    for n in range(8, 19):
        catalog, code, cases = [], {}, []
        def save(x):
            if x is None:
                return None
            label = x.describe()
            if label not in code:
                code[label] = len(catalog)
                catalog.append(label)
            return code[label]
        for k in range(2, n//2+1):
            roots = [launch(n, k, b) for b in (1, 2)]
            if (roots[::-1] != [launch(n, k, b, 3-b) for b in (1, 2)]
                    or roots[0] != launch(n, k, 2, 1)):
                raise ValueError('first transit')
            for d in range(4, n-k+2):
                for h in range(1, n+1):
                    group = []
                    for r in range(n+1):
                        outcomes = [run(n, d, h, r, start, priority, reverse)
                                    for reverse in (False, True)
                                    for priority in (1, 2) for start in roots]
                        ids = [save(x) for x in outcomes]
                        if any(u and not u.log[j % 2][2] for j, u in enumerate(outcomes)):
                            raise ValueError('missed first delivery')
                        normal = ''.join(classify(catalog[v] if v is not None else None)
                                         for v in ids[:4])
                        if normal == 'ABAB':
                            for j in (0, 1):
                                ids.append(strict_controls(n, d, h, r, outcomes[j], j+1, save))
                        group.append(ids)
                    cases.append((k, d, h, group))
        yield dict(n=n, catalog=catalog, groups=cases)


if __name__ == '__main__':
    for row in survey():
        print(json.dumps(row, separators=(',', ':')), flush=True)
