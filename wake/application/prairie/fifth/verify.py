"""Read-only replay using string states, reachability and depth-first colouring."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path


def check(ok, detail):
    if not ok:
        raise ValueError(detail)


def interlocked(n, mask):
    forbidden = {pair for bit, pair in enumerate(('++', '+-', '-+', '--')) if mask & 2**bit}

    def children(x):
        for i, here in enumerate(x):
            if here == '0' and (x[i-1] in '1-' or x[(i+1) % n] in '1-'):
                continue
            if here == '1' and x[i-1] in '0+':
                continue
            y = x[:i] + {'0': '+', '+': '1', '1': '-', '-': '0'}[here] + x[i+1:]
            if y[:2] not in forbidden:
                yield i, y
    return children


def visibility(wire):
    n = len(wire)

    def children(x):
        for i, here in enumerate(x):
            a, b = x[i-1], x[(i+1) % n]
            if here == '0':
                if a not in '0+' or b not in '0+':
                    continue
                if a == '+' and wire[i-1] in ('B', 'L'):
                    continue
                if b == '+' and wire[i] in ('R', 'B'):
                    continue
            if here == '1' and a not in '1-':
                continue
            successor = '+1-0'['0+1-'.index(here)]
            yield i, x[:i] + successor + x[i+1:]
    return children


def replay(row, children, dirty=False):
    n = row['n']
    todo = [''.join(x) for x in product('0+1-' if dirty else '01', repeat=n)]
    graph = {}
    signature = bytearray(2*4**n)
    edges = bad = mobile = 0
    while todo:
        x = todo.pop()
        if x in graph:
            continue
        d = dict(children(x))
        links = graph[x] = list(d.values())
        edges += len(links)
        todo.extend(links)
        code = int(x[::-1].translate(TABLE), 4)
        bits = 2**n + sum(2**i for i in d)
        offset = code*2
        signature[offset:offset+2] = bits.to_bytes(2, 'little')
        closed = x+x[:2]
        legal = not any(p in closed for p in ('+', '-', '11', '000'))
        bad += int(not links and not legal)
        mobile += int(bool(links) and legal)

    # Only active ancestors have negative depth.
    depth = {}
    cyclic = False
    for start in graph:
        if start in depth:
            continue
        stack = [(start, iter(graph[start]))]
        depth[start] = -1
        while stack:
            x, stream = stack[-1]
            y = next(stream, None)
            if y is None:
                depth[x] = max((depth[v]+1 for v in graph[x]), default=0)
                stack.pop()
            elif y not in depth:
                depth[y] = -1
                stack.append((y, iter(graph[y])))
            elif depth[y] < 0:
                cyclic = True
                break
        if cyclic:
            break
    counts = dict(states=len(graph), edges=edges, bad=bad, mobile=mobile,
                  longest=-1 if cyclic else max(depth.values()), sha256=sha256(signature).hexdigest())
    check(all(row[k] == val for k, val in counts.items()), (row, counts))
    if cyclic:
        prefix, cycle = row['prefix'], row['cycle']
        check(dirty or set(prefix[0]) <= set('01'), row)
        check(len(cycle) > 1 and prefix[-1] == cycle[0] == cycle[-1], row)
        for path in (prefix, cycle):
            for x, y in zip(path, path[1:]):
                check(y in graph[x], (row, x, y))
    else:
        check('prefix' not in row and 'cycle' not in row, row)


TABLE = str.maketrans('0+1-', '0123')


def read(name):
    return [json.loads(line) for line in Path(__file__).with_name(name+'.jsonl').read_text().splitlines()]


def passed(r):
    return r['bad'] == r['mobile'] == 0 and r['longest'] >= 0


def summary(label, rows):
    print(label, len(rows), 'graphs', sum(r['states'] for r in rows), 'states',
          sum(r['edges'] for r in rows), 'edges', sum(map(passed, rows)), 'pass')


def audit_edge():
    rows = read('edge')
    check([(r['n'], r['mask']) for r in rows] == list(product(range(3, 9), range(16))), 'edge domain')
    for r in rows:
        replay(r, interlocked(r['n'], r['mask']))
    summary('edge', rows)


def audit_wire():
    rows = read('wire')
    expected = set()
    for n in range(3, 9):
        wires = (set(map(''.join, product('BLR.', repeat=n))) if n < 6 else
                 {c*n for c in '.LR'} | {'B'+'.'*(n-1)})
        expected.update(product([n], wires, [False, True]))
    for r in rows:
        n, w, dirty = r['n'], r['wire'], r['dirty']
        expected.remove((n, w, dirty))
        check(r['predict'] == (w.count('B') > 0 or (not dirty and set(w) == {'R'})), r)
        replay(r, visibility(w), dirty)
    check(not expected, 'wire domain')
    for dirty in (False, True):
        group = [r for r in rows if r['dirty'] == dirty]
        summary('dirty' if dirty else 'clean', group)
        print('prediction errors', [(r['wire'], r['predict']) for r in group
                                    if r['predict'] != passed(r)])


if __name__ == '__main__':
    audit_edge()
    audit_wire()
