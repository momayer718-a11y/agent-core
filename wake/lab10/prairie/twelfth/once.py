"""Experiment 1. The event flag is never given to the sliding clamp."""
from collections import Counter
from clamp import Clamp, Ports, audit, motifs, save, table


def cases():
    for x in motifs(2, 5):
        for m in range(2, 6):
            for d in range(4 * len(x)):
                for j in range(m):
                    yield x, m, d, j


def grade(i, k, j, d):
    if i is None:
        return 'cut'
    if i == j:
        return 'both' if k == d else 'site'
    return 'lag' if k == d else 'neither'


def once(x, m, d, j, stamp, trace=None):
    n = len(x)
    y = ''.join(x[(t-d) % n] for t in range(n))
    ports = Ports(x, j, d, [y] * m)
    c = Clamp(m)
    tape = []
    s = seen = None
    entry = 0
    for t in range(4*m*n*(d+2) + 4*d + 20):
        i, k = c.i, len(c.links)
        a = ports.base[t % n]
        if stamp and t == s:
            a = -a
        tape.append(a)
        v = ports.read(tape, t, i)
        u, lift = c.pull(a, v)
        if lift and s is None:
            s = t + 1
        if not lift:
            entry = t + 1
        if trace is not None:
            trace.append((t, a, i, k, u, v, int(lift)))
        assert k <= min(d, t) and u == tape[t-k]
        if s is not None and t == s + d:
            seen = int(i == j)
        # Continue past the one possible revelation even if the grip is permanent.
        if s is not None and t > s + d and (d - k) % n == 0:
            assert lift and seen is not None
            assert audit(ports, tape, s, d) == [(j, d)]
            return s, seen, i, k, entry, grade(i, k, j, d)
    return s, seen, None, None, None, 'cut'


def build():
    fields = ['s', 'touch', 'port', 'length', 'entry', 'outcome']
    raw = [['x','m','d','j', *fields, *('plain_'+f for f in fields)]]
    counts, bounds = Counter(), Counter()
    for case in cases():
        x, m, d, j = case
        change = once(*case, True)
        plain = once(*case, False)
        raw.append((*case, *change, *plain))
        assert change[0] == plain[0]
        counts[m, d // len(x), change[1], change[-1], plain[-1]] += 1
        bounds[x, m, d] += (change[-1] == 'both')
    hist = Counter((m, hits) for (x, m, d), hits in bounds.items())
    return {
        'once.csv': table(raw),
        'paired.csv': table([['m','lag_in_periods','touch','stamp','plain','count'],
                             *[(*k,v) for k,v in sorted(counts.items())]]),
        'limit.csv': table([['m','exact_per_group','groups'],
                            *[(*k,v) for k,v in sorted(hist.items())]])
    }


if __name__ == '__main__':
    save(build())
