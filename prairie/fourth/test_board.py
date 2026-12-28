"""Independent checks for both of the coordinator's studies, without imports from them."""
from pathlib import Path
import csv
from collections import Counter, defaultdict
from itertools import product
from random import Random

ROOT = Path(__file__).resolve().parent
KEY = '.LRaAbBcCmM'
TARGET = '00010111'


def move(b, x, port):
    r, c, dy, dx = {'W': (2, 0, 0, 1), 'N': (0, 2, 1, 0),
                    'S': (4, 2, -1, 0), 'E': (2, 4, 0, -1)}[port]
    path = []
    m = 0
    bits = f'{x:03b}'+str(int(x in (3, 5, 6, 7)))
    while 0 <= r < 5 and 0 <= c < 5:
        i = r*5+c
        path.append(i)
        assert len(path) <= 100
        symbol = b[i]
        if symbol not in '.LR':
            j = 'abcm'.index(symbol.lower())
            m += (j == 3)
            symbol = 'L' if (bits[j] == '0') != symbol.isupper() else 'R'
        if symbol == 'L':
            dy, dx = -dx, dy
        elif symbol == 'R':
            dy, dx = dx, -dy
        r, c = r+dy, c+dx
    return str(int(max(r, c) == 5)), m, path


def trace(b, port):
    y, m, paths = zip(*(move(b, x, port) for x in range(8)))
    return ''.join(y), sum(m), paths


def qualify(y):
    for step in (1, 2, 4):
        if all(y[i:i+step] == y[i+step:i+2*step] for i in range(0, 8, 2*step)):
            return False
    return y not in ('00010111', '11101000')


def expected(seed):
    gen = Random(seed)
    init = gen.choices(KEY, k=25)
    b = init.copy()
    for _ in range(4096):
        i = gen.randrange(25)
        b[i] = KEY[(KEY.index(b[i])+gen.randrange(1, 11)) % 11]
    return ''.join(init), ''.join(b)


def inspect_boards():
    with (ROOT/'doors.csv').open() as f:
        data = list(csv.DictReader(f))
    with (ROOT/'routes.csv').open() as f:
        paths = list(csv.DictReader(f))
    expect = [(seed, a) for seed in range(42000, 42032) for a in ('old12', 'old0')]
    expect += [(seed, a) for seed in range(61000, 61512)
               for a in ('start', 'fee', 'all', 'shuffle')]
    assert [(int(r['seed']), r['arm']) for r in data] == expect
    match = []
    arms = defaultdict(set)
    support = []
    for row in data:
        b = row['board']
        seed, arm = int(row['seed']), row['arm']
        if arm == 'start':
            initial, last = expected(seed)
            assert initial == b
        if arm == 'all':
            assert b == last
        if arm == 'fee':
            shuf = list(b)
            Random(900000 + seed).shuffle(shuf)
        if arm == 'shuffle':
            assert ''.join(shuf) == b
        good, shared = '', ''
        west = trace(b, 'W')
        used = set().union(*west[2])
        assert int(row['w_cells']) == len(used)
        for p in 'WNES':
            y, m, route = trace(b, p)
            assert row[p] == y and int(row[p.lower() + '_reads']) == m
            if p == 'W' or m or not qualify(y):
                continue
            good += p
            spare = sorted(set().union(*route) - used)
            if not spare:
                shared += p
            if not arm.startswith('old'):
                continue
            edits = changes = 0
            witness = ''
            for i, old in enumerate(b):
                if i in used:
                    continue
                for alt in KEY:
                    if alt == old:
                        continue
                    edits += 1
                    altered = b[:i] + alt + b[i+1:]
                    assert trace(altered, 'W') == west
                    new = trace(altered, p)[0]
                    if new != y:
                        changes += 1
                        witness = witness or f'{i}:{old}>{alt}:{new}'
            match.append(list(map(str, [seed, arm[3:], p, y, ' '.join(map(str, spare)),
                                         sum(not (set(v)-used) for v in route),
                                         edits, changes, witness,
                                         '/'.join(' '.join(map(str, r)) for r in route)])))
        assert (good, shared) == (row['extra'], row['contained'])
        if good:
            arms[seed >= 61256, arm].add(seed)
        if arm == 'fee' and shared and west[:2] == (TARGET, 0):
            support.append((seed, shared, row[shared]))
    assert match == [list(r.values()) for r in paths]
    assert support == [(61071, 'S', '01111111'), (61085, 'S', '01111111')]
    for half, actual in enumerate([(17, 45, 22, 43, 43, 20, 22, 20),
                                   (23, 31, 9, 42, 31, 9, 24, 35)]):
        a, b, c, d = [arms[half, arm] for arm in ('start', 'fee', 'all', 'shuffle')]
        assert tuple(map(len, (a, b, c, d, b-c, c-b, b-d, d-b))) == actual
        print('Doors', half+1, actual)


def test_chain(table, n):
    """Integer states, subset masks and sink elimination over the reachable graph."""
    q = len(table)//4
    places = [q**i for i in range(n)]
    initial = {sum(w*b for w, b in zip(places, bits)): sum(bits)
               for bits in product(range(2), repeat=n)}
    pending = list(initial)
    degree = {}
    pred = defaultdict(list)
    finish = {}
    height = Counter()
    reached_two = False
    while pending:
        x = pending.pop()
        if x in degree:
            continue
        v = [x//w % q for w in places]
        reached_two |= 2 in v
        deltas = []
        for i, a in enumerate(v):
            j = 4*a
            if i and v[i-1] == 1:
                j += 2
            if i+1 < n and v[i+1] == 1:
                j += 1
            if a != table[j]:
                deltas.append(places[i]*(table[j]-a))
        degree[x] = (1 << len(deltas))-1
        if not deltas:
            finish[x] = x
        for mask in range(1, 1+degree[x]):
            y = x + sum(k for i, k in enumerate(deltas) if 1 << i & mask)
            pred[y].append(x)
            if y not in degree:
                pending.append(y)
    stack = list(finish)
    count = 0
    while stack:
        x = stack.pop()
        count += 1
        for y in pred[x]:
            if finish.setdefault(y, finish[x]) != finish[x]:
                return {}
            height[y] = max(height[y], height[x]+1)
            degree[y] -= 1
            if degree[y] == 0:
                stack.append(y)
    if count != len(degree):
        return {}
    result = {}
    for goal in ('any', 'odd'):
        if all(finish[x] == places[-1] * (bool(k) if goal == 'any' else k%2)
               for x, k in initial.items()):
            result[goal] = (max(height.values(), default=0), int(reached_two))
    return result


def families():
    """Post-hoc rectangular decomposition of the surviving ternary table set."""
    for p, r, drop in product('12', '12', '02'):
        quiet = '0' if drop == '2' else '012'
        a = '1' if p == '2' else ('01' if drop == '2' or r == '2' else '012')
        b = '1' if r == '2' else ('01' if drop == '2' else '012')
        for tail in product(quiet, quiet, a, b):
            yield '00'+p+r+'1'+drop+'11'+''.join(tail)


def inspect_chains():
    with (ROOT/'relay.csv').open() as f:
        rows = list(csv.DictReader(f))
    expect = {}
    for q in (2, 3):
        # At length two, no cell has both neighbours lit.
        for used in product(range(q), repeat=3*q-1):
            part = iter((0,)+used)
            base = tuple(next(part) if i % 4 != 3 else 0 for i in range(4*q))
            hits = test_chain(base, 2)
            if not hits:
                continue
            for extra in product(range(q), repeat=q):
                rule = list(base)
                rule[3::4] = extra
                sym = int(all(rule[i+1] == rule[i+2] for i in range(0, len(rule), 4)))
                for task, (depth, two) in hits.items():
                    first = 2 if two else 0
                    times = [depth]
                    for n in range(3, 7):
                        ok = test_chain(rule, n)
                        if task not in ok:
                            break
                        depth, two = ok[task]
                        first = first or n*two
                        times.append(depth)
                    expect[q, task, ''.join(map(str, rule))] = (sym, first, times)
    assert len(rows) == len(expect)
    for row in rows:
        sym, two, times = expect.pop((int(row['states']), row['task'], row['rule']))
        assert (int(row['reflection']), int(row['first_two'])) == (sym, two)
        assert [row['n'+str(n)] for n in range(2, 7)] == list(map(str,times))+['']*(5-len(times))
    assert not expect
    for q in ('2', '3'):
        totals = [sum(r['states']==q and bool(r['n'+str(n)]) for r in rows) for n in range(2, 7)]
        assert totals == ([4, 1, 1, 1, 1] if q == '2' else [1296, 160, 146, 144, 144])
        print('Rules', q, totals)
    assert all(r['task']=='any' and r['reflection']=='0' for r in rows)
    assert Counter(r['first_two'] for r in rows if r['n6'] and r['states']=='3') == {
        '0':81, '2':45, '3':18}
    assert {r['rule'] for r in rows if r['n6'] and r['states']=='2'} == {'00111011'}
    assert {r['rule'] for r in rows if r['n6'] and r['states']=='3'} == set(families())
    assert all(int(r['n6']) > 16 for r in rows if r['n6'] and int(r['first_two']))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Run with assertions enabled')
    inspect_boards()
    inspect_chains()
