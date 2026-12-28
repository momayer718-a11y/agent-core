"""Search homogeneous open chains. Only binary starts, all nonempty changing subsets."""
import csv
from io import StringIO
from itertools import product
from pathlib import Path
import sys

DEST = Path(__file__).with_suffix('.csv')


def test(rule, size, parity):
    solved = {}
    seen_two = False
    depth = 0

    def solve(v):
        nonlocal seen_two
        if v in solved:
            return solved[v]
        solved[v] = None  # reentry or failed subtree
        seen_two |= 2 in v
        flags = (0,) + tuple(int(z == 1) for z in v) + (0,)
        options = []
        for j, old in enumerate(v):
            new = rule[4*old + 2*flags[j] + flags[j+2]]
            options.append((old,) if old == new else (old, new))
        best = -1
        end = None
        for nxt in product(*options):
            if nxt == v:
                continue
            r = solve(nxt)
            if r is None or (end is not None and r[0] != end):
                return None
            end = r[0]
            best = max(best, r[1])
        solved[v] = (end if end is not None else v, best+1)
        return solved[v]

    for state in product(range(2), repeat=size):
        bit = (sum(state) % 2) if parity else int(any(state))
        result = solve(state)
        if result is None or result[0] != (0,)*(size-1) + (bit,):
            return None
        depth = max(depth, result[1])
    return depth, int(seen_two)


def search():
    stream = StringIO()
    write = csv.writer(stream, lineterminator='\n').writerow
    write(['states', 'task', 'rule', 'reflection', 'first_two', 'n2', 'n3', 'n4', 'n5', 'n6'])
    for q in (2, 3):
        for parity, task in enumerate(('any', 'odd')):
            total = [0]*5
            sizes = [set() for _ in total]
            for tail in product(range(q), repeat=4*q-1):
                rule = (0,) + tail
                first = 0
                steps = []
                for n in range(2, 7):
                    found = test(rule, n, parity)
                    if found is None:
                        break
                    longest, two = found
                    if two and not first:
                        first = n
                    total[n-2] += 1
                    sizes[n-2].add(longest)
                    steps.append(longest)
                if steps:
                    sym = all(rule[i+1] == rule[i+2] for i in range(0, len(rule), 4))
                    write([q, task, ''.join(map(str, rule)), int(sym), first,
                           *steps, *(['']*(5-len(steps)))])
            print(q, task, total, [sorted(s) for s in sizes], flush=True)
    return stream.getvalue().encode()


if __name__ == '__main__':
    data = search()
    if sys.argv[1:] == ['--write']:
        with DEST.open('xb') as fp:
            fp.write(data)
    if data != DEST.read_bytes():
        raise ValueError('relay.csv does not match')
