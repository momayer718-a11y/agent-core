"""Fixed order, from the first round onward. Independent absolute clock updates."""
from itertools import product, permutations
from collections import Counter


def show(p):
    return ''.join(map(str, p))


def run(start, order, trace=False):
    p = list(start)
    seen = {}
    ticks = [0] * 5
    t = 0
    while True:
        key = tuple((a - p[0]) % 5 for a in p)
        if key in seen:
            break
        seen[key] = t, ticks.copy()
        if trace:
            print('row', t, show(p), end='')
        for i in order:
            slow = (p[i] - 1) % 5
            if p[i - 1] != slow and p[(i + 1) % 5] != slow:
                p[i] = (p[i] + 1) % 5
                ticks[i] += 1
            if trace:
                print('', show(p), end='')
        if trace:
            print()
        t += 1
    before, old = seen[key]
    advances = [v - u for u, v in zip(old, ticks)]
    assert len(set(advances)) == 1
    if trace:
        print('return', before, 'period', t - before, 'advances', advances[0])
    if not advances[0]:
        return 'stop'
    if any((p[i] - p[i - 1]) % 5 in (2, 3) for i in range(5)):
        return 'far'
    return 'near'


def main():
    print('start stop near far')
    groups = Counter()
    first = None
    for tail in product(range(5), repeat=4):
        p = (0,) + tail
        counts = Counter()
        example = {}
        for order in permutations(range(5)):
            result = run(p, order)
            counts[result] += 1
            example.setdefault(result, order)
        groups[tuple(sorted(counts))] += 1
        if len(counts) == 3 and not first:
            first = p, example
        print(show(p), counts['stop'], counts['near'], counts['far'])
    for key in sorted(groups):
        print('group', '+'.join(key), groups[key])
    if first:
        p, example = first
        for kind in ('stop', 'near', 'far'):
            print('case', show(p), kind, show(example[kind]))
            run(p, example[kind], True)


if __name__ == '__main__':
    main()
