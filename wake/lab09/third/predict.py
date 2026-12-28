"""Freeze all prefixes from case specifications and training labels only."""
import json
from boards import HERE
from clockwork import cases, observe, LABELS, TICKS

METHODS = ('name', 'members', 'reachable', 'time', 'interval', 'state')


def train():
    pairs = [(c, observe(c)['truth']) for c in cases(True)]
    table = {}
    for op in 'KLH':
        rows = [labels for c, labels in pairs if c.op == op]
        table[op] = {metric: ''.join(str(int(sum(int(y[metric][i]) for y in rows)*2 > len(rows)))
                                     for i in range(6)) for metric in LABELS}
    return {case.key(): y for case, y in pairs}, table


def state(c):
    # Two worlds, read delayed values from completed ticks.
    middle = [[c.x], [c.x]]
    sink = [c.x, c.x]
    now = ever = ''
    for t in TICKS:
        for k in (0, 1):
            value = (c.x ^ k) if t == c.f else middle[k][-1]
            if c.l == t and c.op in 'LH':
                value = {'L': 0, 'H': 1}[c.op]
            middle[k].append(value)
            if t >= c.d and c.gate[t-1] == '1':
                sink[k] = middle[k][t-c.d]
        now += str(int(sink[0] != sink[1]))
        ever += str(int('1' in now))
    return dict(ever=ever, now=now)


def interval(c):
    stop = c.l if c.op != 'K' and c.l >= c.f else 7
    ever = now = ''
    active = seen = False
    for t in TICKS:
        if c.gate[t-1] == '1' and t >= c.d:
            active = c.f <= t-c.d < stop
            seen |= active
        ever += str(int(seen))
        now += str(int(active))
    return dict(ever=ever, now=now)


def threshold(c, start):
    first = next((t for t in TICKS if t >= start and c.gate[t-1] == '1'), 7)
    value = ''.join(str(int(t >= first)) for t in TICKS)
    return dict(ever=value, now=value)


def freeze():
    samples, table = train()
    forecasts = {}
    for c in cases(False):
        forecasts[c.key()] = dict(name=table[c.op], members=dict(ever='111111', now='111111'),
                                  reachable=threshold(c, 1), time=threshold(c, c.f+c.d),
                                  interval=interval(c), state=state(c))
    return dict(train=samples, table=table, forecasts=forecasts)


if __name__ == '__main__':
    obj = freeze()
    print(len(obj['train']), obj['table'], len(obj['forecasts']))
    for m in METHODS:
        print(m, [sum(sum(x != y for x,y in zip(row[m][label], row['state'][label]))
                       for row in obj['forecasts'].values()) for label in LABELS])
    with (HERE/'lock.json').open('x') as f:
        json.dump(obj, f, separators=(',', ':'))
        f.write('\n')
