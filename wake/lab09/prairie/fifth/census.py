"""B3/S23. Row stride 32, 12 dead cells of padding in each direction."""
from collections import Counter, defaultdict
from time import process_time
import json

START = process_time()
NAMES = ('block', 'blinker', 'glider')
BASE = [(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)]


def budget():
    if process_time() - START > 1500:
        raise TimeoutError("CPU limit")


def step(x):
    a, b = x >> 32, x << 32
    ones = twos = fours = 0
    for y in (a, b, a >> 1, a << 1, b >> 1, b << 1, x >> 1, x << 1):
        carry = y & ones
        fours ^= twos & carry
        twos ^= carry
        ones ^= y
    # Eight wraps to zero. Neither count is accepted.
    return (x | ones) & twos & ~fours


def grid(coords):
    return sum(1 << (32*(i+12)+j+12) for i, j in coords)


def cells(x):
    while x:
        z = x & -x
        i, j = divmod(z.bit_length()-1, 32)
        yield i-12, j-12
        x ^= z


def forms():
    d = {'block': {((0, 0), (0, 1), (1, 0), (1, 1))},
         'blinker': {tuple((i, 0) for i in range(3)), tuple((0, i) for i in range(3))},
         'glider': set()}
    x = grid(BASE)
    for _ in range(4):
        for a in (-1, 1):
            for b in (-1, 1):
                s = [(a*i, b*j) for i, j in cells(x)]
                u, v = map(min, zip(*s))
                d['glider'].add(tuple(sorted((i-u, j-v) for i, j in s)))
        x = step(x)
    assert len(d['glider']) == 16
    return d


def ones(n):
    while n:
        z = n & -n
        yield z
        n ^= z


def subs(n):
    k = n
    while k:
        yield k
        k = (k-1) & n


def world(n, w):
    return grid(divmod(z.bit_length()-1, w) for z in ones(n))


def templates(w):
    tags, small = {}, defaultdict(list)
    for name, shapes in forms().items():
        for shape in shapes:
            h, l = map(max, zip(*shape))
            for r in range(-12, 16-h):
                for c in range(-12, w+12-l):
                    coords = [(r+i, c+j) for i, j in shape]
                    tags[grid(coords)] = name
                    if 0 <= r < 4-h and 0 <= c < w-l:
                        small[name].append(sum(1 << (i*w+j) for i, j in coords))
    return tags, small


def table(w, tags):
    labels = [0] * (1 << (4*w))
    after = [0] * len(labels)
    for n in range(len(labels)):
        if n % 4096 == 0:
            budget()
        x = after[n] = step(world(n, w))
        for _ in range(11):
            if not x:
                break
            x = step(x)
        if x in tags:
            labels[n] = x
    return labels, after


def merge(p, q, s, w):
    x, y, z = (world(n, w) for n in (p, q, s))
    for t in range(13):
        if x == y == z:
            return t
        x, y, z = step(x), step(y), step(z)
    raise ValueError(s)


def details(p, q, s, w, labels):
    goal = labels[s]

    def minimal(a):
        return all(labels[k] != goal for k in subs(a) if k != a)

    def sufficient(a):
        return all(labels[a | k] == goal for k in subs(s ^ a))

    return [s, p, q, merge(p, q, s, w), minimal(p), minimal(q), sufficient(p), sufficient(q)]


def score(w, labels, after, tags, small):
    stats = {k: dict(starts=0, splits=0, cm=[[0]*4 for _ in range(4)]) for k in NAMES}
    groups = defaultdict(Counter)
    rows, hits = [], []
    for s, x in enumerate(labels):
        if not x:
            continue
        kind = tags[x]
        k = s.bit_count()
        stats[kind]['starts'] += 1
        stats[kind]['splits'] += (1 << (k-1))-1
        good = sum(labels[s ^ z] == x for z in ones(s))
        groups[kind, k].update(yes=good, total=k)
        rows.append([s, kind, list(cells(x)), good])
        # Each partition occurs once, q contains the most significant bit.
        for p in subs(s ^ (1 << (s.bit_length()-1))):
            q = s ^ p
            assert not (after[s] & after[p] & after[q])
            if labels[p] == labels[q] == x:
                hits.append(details(p, q, s, w, labels))
        budget()
    for s, kind, _, good in rows:
        k = s.bit_count()
        g = groups[kind, k]
        lookup = 2*(g['yes']-good) > g['total']-k
        for z in ones(s):
            a = s ^ z
            y = labels[a] == labels[s]
            pattern = any(a & t == t for t in small[kind])
            for cm, pred in zip(stats[kind]['cm'], [True, False, lookup, pattern]):
                cm[2*int(not pred) + int(not y)] += 1
    return dict(width=w, stats=stats, rows=rows, hits=sorted(hits))


def save(name, data):
    with open(name, 'x') as f:
        for key in ('width', 'stats'):
            print(json.dumps(data[key], separators=(',', ':')), file=f)
        for key in ('rows', 'hits'):
            print(key, len(data[key]), file=f)
            for r in data[key]:
                print(json.dumps(r, separators=(',', ':')), file=f)


def run(w, name):
    assert 4 <= w <= 5
    tags, small = templates(w)
    labels, after = table(w, tags)
    data = score(w, labels, after, tags, small)
    save(name, data)
    print(data['stats'])
    for kind in NAMES:
        h = [a for a in data['hits'] if tags[labels[a[0]]] == kind]
        print(kind, len(h), len({r[0] for r in h}), Counter(tuple(r[3:]) for r in h), h[:4])
    print('CPU seconds', process_time()-START)


if __name__ == '__main__':
    run(4, 'square.txt')
