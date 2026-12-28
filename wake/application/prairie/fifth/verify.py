"""Read-only replay using string states, reachability and depth-first colouring."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from cases import explain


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

    validate(row, graph, signature, dirty, edges, bad, mobile)


def validate(row, graph, signature, dirty, edges, bad, mobile):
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
          sum(r['edges'] for r in rows), 'edges', sum(map(passed, rows)), 'pass', sum(r['longest'] < 0 for r in rows), 'cyclic',
          sum(r['bad'] > 0 for r in rows), 'with bad sinks')


def audit_edge():
    rows = read('edge')
    check([(r['n'], r['mask']) for r in rows] == list(product(range(3, 9), range(16))), 'edge domain')
    for r in rows:
        replay(r, interlocked(r['n'], r['mask']))
        check(passed(r) == bool(r['mask'] & 1), r)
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
        check(passed(r) == (r['predict'] or w in ('LLL', 'RRR')), r)
    check(not expected, 'wire domain')
    for dirty in (False, True):
        group = [r for r in rows if r['dirty'] == dirty]
        summary('dirty' if dirty else 'clean', group)
        print('prediction errors', [(r['wire'], r['predict']) for r in group
                                    if r['predict'] != passed(r)])


def three_values(x, pair):
    n = len(x)
    for i, p in enumerate(x):
        if p == '1':
            if x[i-1] not in '1-':
                continue
            step = '-'
        elif p == '-':
            step = '0'
        elif p == '0':
            if x[2 if i == 1 else i-1] in '1-':
                continue
            step = 'a'
        elif p == 'a':
            other = x[0 if i == 1 else (i+1) % n]
            if other in '1-' or (i < 2 and pair[i][0] == 'E' and other in 'cy+'):
                continue
            step = 'u'
        elif p == 'u':
            step = '+' if i < 2 else '1'
        elif p == '+':
            other = x[1-i]
            choice = 'G'
            if other in '1-':
                choice = pair[i][2]
            elif other in '+cy':
                choice = pair[i][1]
            if choice == 'W':
                continue
            step = 'c' if choice == 'C' else 'y'
        else:
            step = '0' if p == 'c' else '1'
        yield i, x[:i]+step+x[i+1:]


def terminal_ok(x):
    ring = x.replace('a', '0')
    return set(ring) <= set('01') and '11' not in ring*2 and '000' not in ring*2


def audit_split(row, alphabets, children, lit='1-'):
    dirty, n = row['dirty'], row['n']
    capacity = 1
    strides = []
    for chars in alphabets:
        strides.append({ch: j*capacity for j, ch in enumerate(chars)})
        capacity *= len(chars)
    signature = bytearray(4*capacity)
    clean = [''.join(z) for z in product('01', repeat=n)]
    todo = [''.join(z) for z in product(*alphabets)] if dirty else clean.copy()
    graph = {}
    bad = edges = mobile = cache = 0
    while todo:
        x = todo.pop()
        if x in graph:
            continue
        index = sum(d[c] for d, c in zip(strides, x))
        code = 2**31
        adj = graph[x] = []
        for i, y in children(x):
            code += (alphabets[i].find(y[i])+1)*16**i
            adj.append(y)
            if y not in graph and not dirty:
                todo.append(y)
        signature[index*4:index*4+4] = code.to_bytes(4, 'little')
        edges += len(adj)
        if not adj and not terminal_ok(x):
            bad += 1
    if 'roles' in row:
        # Post-hoc attribution only. Do not change the registered failure test.
        for x, links in graph.items():
            if not links and not terminal_ok(x):
                check('b' in x and terminal_ok(x.replace('b', '0')), (row, x))
        explain(row, graph, check)
    for x in clean:
        if terminal_ok(x):
            cache += bool(graph[x])
            reached = {x}
            fringe = {x}
            while fringe:
                fringe = {y for z in fringe for y in graph[z]} - reached
                reached.update(fringe)
            if any(''.join('1' if c in lit else '0' for c in y) != x for y in reached):
                mobile += 1
    check(row['cache'] == cache and ('stop' in row) == bool(bad), row)
    if bad:
        stop = row['stop']
        check(dirty or stop[0] in clean, row)
        check(not graph[stop[-1]] and not terminal_ok(stop[-1]), row)
        check(all(y in graph[x] for x, y in zip(stop, stop[1:])), row)
    validate(row, graph, signature, dirty, edges, bad, mobile)


def audit_contacts():
    rows = read('contact')
    types = [''.join(v) for v in product('ED', 'WCG', 'CG')]
    cases = {(n, p, q, d) for n, p, q, d in product(range(3, 7), types, types, [True, False])
             if n != 6 or d}
    for r in rows:
        p, q = r['pair']
        n = r['n']
        cases.remove((n, p, q, r['dirty']))
        pred = {p[1], q[1]} == {'C', 'W'} and all(
            t[2] == 'C' and t[:2] != 'DC' for t in (p, q))
        check(r['predict'] == pred, r)
        check(passed(r) == pred, r)
        audit_split(r, ['0au+yc1-']*2+['0au1-']*(n-2), lambda x: three_values(x, r['pair']))
    check(not cases, 'contact domain')
    summary('contact', rows)
    print('prediction errors', sum(passed(r) != r['predict'] for r in rows))


def binary_rules(config):
    n = config['n']
    roles, pre, post = config['roles'], config['pre'], config['post']
    # Explicit pair (F,L) by public phase. The two outputs are never sampled together.
    signal = {ch: pair for chars, pair in [('0abug', (0, 0)), ('+tyc', (1, 0)),
                                         ('s', (1, 1)), ('1-', (0, 1))] for ch in chars}
    programs = []
    for i in range(n):
        if i >= 2:
            ops = {'0': (i-1, 'L', 'a', None), 'a': ((i+1) % n, 'L', 'u', None), 'u': '1'}
        else:
            lead = pre if roles[i] == 'C' else 'L'
            ops = {'0': (n-1 if i == 0 else 2, 'L', 'a', None),
                   'a': (1-i, lead[0], 'b' if lead in ('FL', 'LF') else 'u', None),
                   'b': (1-i, lead[-1], 'u', None),
                   'u': '+', 'c': '0', 'y': {'G': 'g', 'B': 's'}[config['bridges'][i]],
                   's': '1', 'g': '1'}
            for src, pin, dst in zip('+t', post[i], 'ty'):
                on = None if (roles[i]+pin == 'WF') else 'c'
                ops[src] = (1-i, pin, dst, on)
        ops['1'] = (i-1, 'L', None, '-')
        ops['-'] = '0'
        for src, action in ops.items():
            if isinstance(action, tuple):
                check(all(v is None or signal[v] == signal[src] for v in action[2:]), action)
            else:
                check(sum(a != b for a, b in zip(signal[src], signal[action])) == 1, action)
        programs.append(ops)

    def children(x):
        for i, c in enumerate(x):
            action = programs[i][c]
            if isinstance(action, tuple):
                source, pin, zero, one = action
                out = (zero, one)[signal[x[source]]['FL'.index(pin)]]
            else:
                out = action
            if out:
                yield i, x[:i]+out+x[i+1:]
    return children


def audit_bits():
    rows = read('bits')
    keys = set(product(range(3, 6), ['WC', 'CW'], ['L', 'F', 'LF', 'FL'],
                       ['GG', 'GB', 'BG', 'BB'], ['LF', 'FL'], ['LF', 'FL'], [True, False]))
    for r in rows:
        n = r['n']
        keys.remove((n, r['roles'], r['pre'], r['bridges'], *r['post'], r['dirty']))
        pred = 'G' not in r['bridges'] and 'LF' not in r['post'] and set(r['pre']) == set('FL')
        check(pred == r['predict'], r)
        letters = []
        for b, role in zip(r['bridges'], r['roles']):
            abc = '0abu+tycs1-'
            if role == 'W' or len(r['pre']) == 1:
                abc = abc.replace('b', '')
            letters.append(abc.replace('s', 'g') if b == 'G' else abc)
        check(passed(r) == (pred and r['pre'] == 'LF'), r)
        audit_split(r, letters+['0au1-']*(n-2), binary_rules(r), '1-s')
    check(not keys, 'bits domain')
    summary('bits', rows)
    print('prediction errors', sum(passed(r) != r['predict'] for r in rows))


if __name__ == '__main__':
    audit_edge()
    audit_wire()
    audit_contacts()
    audit_bits()
