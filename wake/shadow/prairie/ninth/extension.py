"""Finite checks for the three cases in the all-odd proof.

This works on open words. Every path replaces only two adjacent letters.
"""
from itertools import product
from collections import Counter
import json

SYMS = 'A+B-'
PAIRS = [''.join(p) for p in product(SYMS, repeat=2)]


def require(test, msg):
    if not test:
        raise ValueError(msg)


def table(name):
    # A digit changes (a,b) to (a+digit,b-digit). The two visible
    # neighbor offsets relative to the changing station are -a and b.
    order = [(a, b) for a in range(4) for b in range(a, 4)]
    t = {}
    for key in PAIRS:
        a, b = map(SYMS.index, key)
        d = int(name[order.index(tuple(sorted(((-a) % 4, b))))])
        t[key] = SYMS[(a+d) % 4] + SYMS[(b-d) % 4]
    return t


def relabel(t, src, dst):
    change = str.maketrans(src, dst)
    return {k.translate(change): v.translate(change) for k, v in t.items()}


def route(t, start, goals):
    queue = [start]
    parent = {start: None}
    for w in queue:
        if w in goals:
            path = []
            while w is not None:
                path.append(w)
                w = parent[w]
            return path[::-1]
        for i in range(len(w)-1):
            z = w[:i] + t[w[i:i+2]] + w[i+2:]
            if z not in parent:
                queue.append(z)
                parent[z] = w
    return []


def proof(name):
    t = table(name)
    flip = t['+A'] == '+A'
    if flip:
        t = relabel(t, '+-', '-+')
    opposed = t['+B'] == '+B'
    exchange = opposed and not route(t, 'BB', ['AA'])
    if exchange:
        t = relabel(t, 'AB+-', 'BA-+')
    expected = {'++':'++', '--':'--', '+A':'A+', 'A-':'-A', 'A+':'A+', '-A':'-A'}
    expected.update({'+B':'+B', 'B-':'B-', 'B+':'+B', '-B':'B-'} if opposed else
                    {'+B':'B+', 'B-':'-B', 'B+':'B+', '-B':'-B'})
    require(all(t[k] == z for k, z in expected.items()), 'motion '+name)
    require({t['AB'], t['BA']} == {'++', '--'}, 'mixed marker output')
    paths = {}

    def show(w, *goals):
        p = route(t, w, goals)
        require(p, name + ' has no local rewrite for ' + w)
        paths[w] = p

    if not opposed:
        kind = 'aligned'
        show('+-', 'AA', 'BB')
        for e, f in (('A', 'B'), ('B', 'A')):
            if route(t, e*2, [f*2]):
                show(e*2, f*2)
            else:
                show('+'+e*2, '+'+f*2, f*2+'+')
                show(e*4, '+'+f*2+'-', '-'+f*2+'+')
    elif route(t, 'AA', ['BB']):
        kind = 'opposed'
        show('AA', 'BB')
        show('BB', 'AA')
        show('+-', 'AA', 'BB')
        show('-+', 'AA', 'BB')
    else:
        kind = 'oneway'
        show('BB', 'AA')
        show('+-', 'AA')
        show('-+', 'AA')
        for sign in '+-':
            show('AA'+sign, sign+'AA')
            show(sign+'AA', 'AA'+sign)
        for w, a, b in [('AAAAAA', 2, 0), ('AAAAA++', 1, 0), ('AA+A+', 0, 1)]:
            goals = [''.join(v) for v in product('A+B', repeat=len(w))
                     if v.count('A') == a and v.count('B') == b]
            show(w, *goals)
    return kind, int(flip), int(exchange), ''.join(t[k] for k in PAIRS), paths


def experiment(lines):
    rows = ['rule,case,swap_signs,add_two,normalized_outputs,paths']
    certs, ids = {}, {}
    for row in lines[1:]:
        _, name, n5, n7 = row.split(',')
        if n5+n7 != '11':
            continue
        case, flip, exchange, outputs, paths = proof(name)
        code = json.dumps(paths, sort_keys=True)
        if code not in ids:
            ids[code] = 'p'+str(len(ids)+1)
            certs[ids[code]] = paths
        rows.append(f'{name},{case},{flip},{exchange},{outputs},{ids[code]}')
    require(len(rows) == 289, 'paired count')
    return rows, json.dumps(certs, ensure_ascii=True, indent=2)+'\n'


if __name__ == '__main__':
    from pathlib import Path
    rows, certs = experiment(Path('passed.csv').read_text().splitlines())
    Path('extension.csv').write_text('\n'.join(rows)+'\n')
    Path('rewrites.json').write_text(certs)
    print(Counter(row.split(',')[1] for row in rows[1:]))
    print(len(json.loads(certs)), 'distinct sets of paths')
