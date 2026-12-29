"""A queue of unlabelled directional strips. A gate has one holding place."""
from collections import Counter, defaultdict
from itertools import product
from typing import NamedTuple
from pathlib import Path


def render(header, rows):
    return header+'\n'+''.join(','.join(map(str, row))+'\n' for row in rows)


def write(tables):
    for name, header, data in tables:
        text = render(header, data)
        print(name, len(data), len(text))
        Path(name+'.csv').write_bytes(text.encode('ascii'))


def words(n):
    bags = defaultdict(list)
    for w in product('01', repeat=n):
        if 0 < w.count('1') < n:
            bags[w.count('1')].append(''.join(w))
    return bags


def rotate(x, i):
    i %= len(x)
    return x[i:]+x[:i]


def distance(x, y):
    return sum(a != b for a, b in zip(x, y, strict=True))


class History(NamedTuple):
    path: list
    start: int
    wrong: list

    def summary(self):
        length = len(self.path)-self.start
        losses = sum(self.wrong[self.start:])
        steady = -1 if losses else max((i+1 for i, miss in enumerate(self.wrong)
                                        if miss), default=0)
        return self.start, length, losses, steady


def run(tape, order, mode='load'):
    queue, hook, p = order, '', 0
    path, wrong, seen = [], [], {}
    while True:
        state = queue, hook, p
        if state in seen:
            return History(path, seen[state], wrong)
        if len(path) == 100000:
            raise RuntimeError(('cutoff', tape, order, mode))
        seen[state] = len(path)
        path.append(state)
        vane, queue = queue[0], queue[1:]
        light = vane != tape[p]
        wrong.append(light)
        if hook:
            queue += vane+hook
            hook = ''
        elif mode == 'all' or (mode == 'load' and light):
            hook = vane
        else:
            queue += vane
        p = (p+1) % len(tape)


def test(tape, order):
    err = distance(tape, order)
    load = run(tape, order)
    start, period, losses, steady = load.summary()
    base = run(tape, order, 'fifo').summary()
    blind = run(tape, order, 'all').summary()
    retained = reset = -1
    if not losses:
        q, hold, p = load.path[start]
        assert not hold
        retained = run(rotate(tape, p), q, 'fifo').summary()[2]
        reset = run(rotate(tape, p), rotate(order, start), 'fifo').summary()[2]
    phase_only = int(tape in order+order)
    formed = int(not losses and not phase_only and retained == 0 and reset > 0)
    return (len(tape), tape, order, err, phase_only,
            start, period, losses, steady, *base[:3], *blind[:3],
            retained, reset, formed)


HEADER = ('n,tape,order,initial_errors,rotation,enter,period,losses,perfect_from,'
          'fifo_enter,fifo_period,fifo_losses,blind_enter,blind_period,blind_losses,'
          'replay_losses,reset_losses,formed')
SUMMARY = ('n,total,initial_perfect,learned,formed,blind_perfect,improved_partial,'
           'unchanged_wrong,worse,max_enter,max_period,max_perfect_from')


def overview(n, rows):
    return (n, len(rows), sum(r[3] == 0 for r in rows),
            sum(r[3] > 0 and not r[7] for r in rows), sum(r[-1] for r in rows),
            sum(r[14] == 0 for r in rows),
            sum(0 < r[7]*n < r[3]*r[6] for r in rows),
            sum(0 < r[7]*n == r[3]*r[6] for r in rows),
            sum(r[7]*n > r[3]*r[6] for r in rows),
            max(r[5] for r in rows), max(r[6] for r in rows),
            max(r[8] for r in rows))


def sweep():
    tables, totals = [], []
    for n in range(3, 10):
        rows = [test(t, w) for bag in words(n).values() for t in bag for w in bag]
        totals.append(overview(n, rows))
        tables.append(('hook'+str(n), HEADER, rows))
    assert sum(r[1] for r in totals) < 5000000
    return tables+[('single', SUMMARY, totals)]


if __name__ == '__main__':
    tables = sweep()
    write(tables)
    print(SUMMARY, *tables[-1][2], sep='\n')
    rows = [r for t in tables[:-1] for r in t[2]]
    print([sum(x) for x in list(zip(*tables[-1][2]))[1:9]])
    for pred in (lambda r: r[-1], lambda r: r[7], lambda r: r[7] and not r[4],
                 lambda r: r[7]*r[0]>r[3]*r[6]):
        print(next((r for r in rows if pred(r)), None))
    print(Counter((r[6]//r[0], r[14] == 0, r[-1]) for r in rows))
