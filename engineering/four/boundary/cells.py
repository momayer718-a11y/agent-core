"""Passive local readers and a separate synthetic scoring harness."""
from collections import deque
from itertools import product


class Reader:
    def __init__(self):
        self.log = deque(maxlen=7)

    def observe(self, left, own, right):
        self.log.append((left, own, right))
        rows = list(self.log)

        def choose(inward):
            ports = []
            for side in (-1, 1):
                a, b = (1+side, 1) if inward else (1, 1+side)
                if all(old[a] == new[b] for old, new in zip(rows, rows[1:])):
                    ports.append(side)
            return ports[0] if len(ports) == 1 else 0

        src, dst = choose(True), choose(False)
        forecast = (rows[-1][1+src], own) if src and dst else None
        return src, dst, forecast


def run(seed, d, mode):
    readers = [Reader() for _ in seed]
    tapes = [deque(seed[(i-k*d) % 6] for k in range(6)) for i in range(6)]
    state = seed
    for t in range(13):
        reports = tuple(r.observe(state[i-1], state[i], state[(i+1)%6])
                        for i, r in enumerate(readers))

        def advance(bits):
            if mode == 'tape':
                return tuple(tape[1] for tape in tapes)
            turn = -d if mode == 'reverse' and t >= 6 else d
            out = [0]*6
            for i, bit in enumerate(bits):
                out[(i+turn)%6] = bit
            return tuple(out)

        nxt = advance(state)
        edges = set()
        for i in range(6):
            copy = list(state)
            copy[i] ^= 1
            for j, bit in enumerate(advance(copy)):
                if bit != nxt[j]:
                    edges.add((i, j))
        yield state, reports, edges, nxt
        state = nxt
        for tape in tapes:
            tape.rotate(-1)


def cases():
    for bits in product(range(2), repeat=6):
        for d in (-1, 1):
            yield bits, d


def group(bits):
    if sum(bits) == 1:
        return 'single'
    return 'symmetric' if bits[:2]*3 == bits else 'other'


def count(mode):
    first = 0
    rows = [[0]*5 for _ in range(13)]
    groups = {g: [0]*4 for g in ('single', 'symmetric', 'other')}
    for bits, d in cases():
        totals = groups[group(bits)]
        totals[0] += 1
        stable = True
        for t, (_, reports, edges, nxt) in enumerate(run(bits, d, mode)):
            perfect = True
            for i, (src, dst, pred) in enumerate(reports):
                a = ((i+src)%6, i) in edges
                b = (i, (i+dst)%6) in edges
                valid = pred == (nxt[i], nxt[(i+dst)%6])
                for k, ok in enumerate((a, b, pred is not None, a and b, valid)):
                    rows[t][k] += ok
                perfect &= a and b
            if t == 1 and group(bits) == 'single':
                first += perfect
            if t == 6:
                base = [r[:2] for r in reports]
                totals[1] += perfect
            if t >= 6:
                stable &= perfect and base == [r[:2] for r in reports]
            if t == 12:
                totals[2] += perfect
                totals[3] += stable
    return rows, groups, first


if __name__ == '__main__':
    for mode in ('steady', 'reverse', 'tape'):
        print(mode, count(mode))
