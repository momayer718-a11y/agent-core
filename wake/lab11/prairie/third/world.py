"""Finite pulse experiment. Bit zero is the rightmost bit of an integer."""
from random import Random
from functools import cache
from math import lcm
import json


def draw(rng):
    rules = [(rng.sample(range(10), 3), rng.randrange(256)) for _ in range(10)]
    return rules, rng.randrange(1024)


def engine(rules):
    @cache
    def step(x):
        y = 0
        for i, ((a, b, c), table) in enumerate(rules):
            k = ((x >> a) & 1) + 2*((x >> b) & 1) + 4*((x >> c) & 1)
            y |= ((table >> k) & 1) << i
        assert 0 <= x < 1024 and 0 <= y < 1024
        return y
    return step


def orbit(step, x):
    seen, path = {}, []
    while x not in seen:
        seen[x] = len(path)
        path.append(x)
        x = step(x)
    return path, seen[x]


def at(trace, t):
    path, start = trace
    if t >= len(path):
        t = start + (t-start) % (len(path)-start)
    return path[t]


def compare(step, x, y):
    a, b = orbit(step, x), orbit(step, y)
    start = max(a[1], b[1])
    period = lcm(len(a[0])-a[1], len(b[0])-b[1])
    first, recurrent = -1, False
    for t in range(start+period):
        if (at(a, t) ^ at(b, t)) & 3:
            if first < 0:
                first = t
            if t >= start:
                recurrent = True
                break
    return [first, recurrent]


def trial(seed):
    rng = Random(seed)
    rules, sender = draw(rng)
    emit = engine(rules)
    word = ''
    for _ in range(12):
        word += str(sender & 1)
        sender = emit(sender)
    rev = word[0] + word[10:0:-1] + word[-1]
    rules, initial = draw(rng)
    step = engine(rules)

    def receive(bits):
        x = initial
        for bit in bits:
            x = step(x) ^ int(bit)
        trace = orbit(step, x)
        end = at(trace, 1024)
        assert orbit(step, end)[1] == 0
        return end

    x, y, z = map(receive, (word, rev, '0'*12))
    assert word != rev or x == y
    same = compare(step, x, y)[0] < 0
    probes = []
    if x != y and same:
        probes = [compare(step, x ^ (1 << i), y ^ (1 << i)) for i in range(10)]
    return dict(seed=seed, word=word, states=[x, y, z], same=same,
                separate=y not in orbit(step, x)[0],
                changed=compare(step, x, z)[0] >= 0, probes=probes)


def line(seed):
    return json.dumps(trial(seed), separators=(',', ':')) + '\n'


if __name__ == '__main__':
    for seed in range(31000, 35096):
        print(line(seed), end='')
