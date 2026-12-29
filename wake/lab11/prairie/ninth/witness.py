"""Construct a common prefix and repeatable query loop for any positive case."""
from itertools import product
from pathlib import Path
import sys
from join import rows, go
from flowcheck import groups

HISTORY = [('AABABB', 'ABAABB'), ('AAABBB', 'BBBAAA')]


def paths(table, origins):
    nodes = sorted(set(origins))
    incoming = {p: [] for p in nodes}
    arcs = {}
    for p in nodes:
        x, y = p
        arcs[p] = []
        for side in range(2):
            a, c = table[x][side]
            b, d = table[y][side]
            q = a, b
            arcs[p].append((q, d - c))
            if q not in incoming:
                incoming[q] = []
                nodes.append(q)
            incoming[q].append((p, 'AB'[side]))
    loops = {}
    for _, group in groups(arcs):
        # One marked edge and a path back to its tail are enough per component.
        chosen = min(((p, i, q) for p in group for i, (q, diff) in enumerate(arcs[p])
                      if diff and q in group), default=None)
        if chosen is None:
            continue
        start, i, after = chosen
        suffix = {start: ''}
        work = [start]
        for q in work:
            if after in suffix:
                break
            for p, letter in incoming[q]:
                if p in group and p not in suffix:
                    suffix[p] = letter + suffix[q]
                    work.append(p)
        loops[start] = 'AB'[i] + suffix[after]
    routes = {p: ('', p) for p in loops}
    queue = sorted(routes)
    for q in queue:
        prefix, dest = routes[q]
        for p, letter in incoming[q]:
            if p not in routes:
                routes[p] = (letter + prefix, dest)
                queue.append(p)
    return routes, loops


def play(table, p, routes, loops):
    prefix, dest = routes[p]
    loop = loops[dest]
    assert tuple(go(table, x, prefix)[0] for x in p) == dest
    (a, u), (b, v) = (go(table, x, loop) for x in dest)
    assert (a, b) == dest and u != v
    return prefix, dest, loop, u, v


def single(rule, n, start, pair):
    assert len(rule) == 4 and set(rule) <= set('0123')
    assert 1 <= n <= 8 and len(start) == n and set(start) <= set('01')
    assert pair in (0, 1)
    table = list(rows(tuple(map(int, rule)), n))[-1][1]
    if any(None in r for r in table):
        print('excluded: internal loop')
        return
    p = tuple(go(table, int(start, 2), w)[0] for w in HISTORY[pair])
    routes, loops = paths(table, [p])
    fmt = '0' + str(n) + 'b'
    print('after', *(format(x, fmt) for x in p))
    if p not in routes:
        print('no infinite readout')
        return
    prefix, dest, loop, u, v = play(table, p, routes, loops)
    print('prefix', prefix or '-')
    print('at loop', *(format(x, fmt) for x in dest))
    print('repeat', loop)
    print('exits', u, v)


def main():
    totals = [0, 0]
    data = Path(__file__).with_name('switches.txt').read_text().splitlines()
    records = {(s[0], int(s[1])): s for line in data if line[0].isdigit()
               for s in [line.split()] if int(s[5])}
    for rule in product(range(4), repeat=4):
        code = ''.join(map(str, rule))
        for n, table in rows(rule, 8):
            if (code, n) not in records:
                continue
            row = records.pop((code, n))
            cases = [[tuple(go(table, x, word)[0] for word in words)
                      for x in range(len(table))] for words in HISTORY]
            routes, loops = paths(table, cases[0] + cases[1])
            for k, starts in enumerate(cases):
                count = 0
                for p in starts:
                    if p in routes:
                        play(table, p, routes, loops)
                        count += 1
                assert count == int(row[10 + 6 * k])
                totals[k] += count
    assert not records and totals == [10046, 22696]
    print('closed walks', *totals)
    single('0210', 2, '00', 0)


if __name__ == '__main__':
    if len(sys.argv) == 1:
        main()
    else:
        code, size, bits, index = sys.argv[1:]
        single(code, int(size), bits, int(index))
