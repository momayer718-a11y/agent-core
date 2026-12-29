"""Stable compression and exact reachability of labelled pieces."""
from itertools import combinations
from math import factorial, lcm
import json

ACTIONS = 'LRUD'
LIMIT = 2_000_000


class Plate:
    def __init__(self, rows, cols, blocks=()):
        self.free = sorted(set(range(rows*cols))-set(blocks))
        self.paths = {}
        for action in ACTIONS:
            lines = []
            horizontal = action in 'LR'
            for a in range(rows if horizontal else cols):
                run = []
                for b in range(cols if horizontal else rows):
                    cell = a*cols+b if horizontal else b*cols+a
                    if cell in blocks:
                        if run:
                            lines.append(run)
                        run = []
                    else:
                        run.append(cell)
                if run:
                    lines.append(run)
            self.paths[action] = lines
        self.cache = {}

    def mapping(self, positions, action):
        key = positions, action
        if key not in self.cache:
            m = {}
            for line in self.paths[action]:
                old = [z for z in line if z in positions]
                j = 0 if action in 'LU' else len(line)-len(old)
                m.update(zip(old,line[j:]))
            self.cache[key] = m
        return self.cache[key]

    def move(self, pieces, action):
        m = self.mapping(tuple(sorted(pieces)), action)
        return tuple(m[v] for v in pieces)

    def operate(self, pieces, word):
        for step in word:
            pieces = self.move(pieces, step)
        return pieces

    def returns(self, origin, actions=ACTIONS):
        # A nonempty word must end in one of the four packed directions.
        same = {tuple(range(len(origin)))}
        if all(self.move(origin,a) != origin for a in actions):
            return same
        seen, stack = {origin}, [origin]
        while stack:
            x = stack.pop()
            for a in actions:
                y = self.move(x,a)
                if y not in seen:
                    if len(seen) >= LIMIT:
                        return None
                    seen.add(y)
                    stack.append(y)
                    if tuple(sorted(y)) == origin:
                        same.add(tuple(origin.index(i) for i in y))
        return same


def lengths(p):
    remaining = set(range(len(p)))
    sizes = []
    while remaining:
        i = min(remaining)
        d = 0
        while i in remaining:
            remaining.remove(i)
            d += 1
            i = p[i]
        sizes.append(d)
    return tuple(sorted(sizes))


def compose(p,q):
    return tuple(q[i] for i in p)


def inspect(group, n):
    if group is None:
        return None
    order = len(group)
    orbits = len({p[0] for p in group})
    swaps = sum(sum(i!=x for i,x in enumerate(p)) == 2 for p in group)
    cyclic = any(lcm(*lengths(p)) == order for p in group)
    abelian = cyclic or all(compose(p,q)==compose(q,p) for p in group for q in group)
    return (order, orbits == n, swaps, order == factorial(n), abelian, cyclic)


def census():
    for rows, cols in sorted(((h,w) for h in range(2,5) for w in range(2,5)),
                             key=lambda v:(v[0]*v[1],v)):
        plate = Plate(rows,cols)
        for n in range(2,rows*cols):
            catalog, data = [], []
            for x in combinations(plate.free,n):
                rec = inspect(plate.returns(x),n)
                if any(len(plate.returns(x,axis)) != 1 for axis in ('LR','UD')):
                    raise ValueError('axis control')
                if rec not in catalog:
                    catalog.append(rec)
                data.append(catalog.index(rec))
            yield dict(rows=rows,cols=cols,n=n,catalog=catalog,data=data)


def shapes(n, bound):
    if not n:
        yield ()
    for j in range(1,min(bound,n)+1):
        for tail in shapes(n-j,j):
            yield (j,)+tail


def turn(shape):
    # The rows shrink toward the bottom. Order within every line is preserved.
    w, h = shape[0], len(shape)
    cols = [[] for _ in range(w)]
    i = 0
    for count in shape:
        for x in range(w-count,w):
            cols[x].append(i)
            i += 1
    out = [[] for _ in range(h)]
    for col in cols:
        for y,tile in enumerate(col,h-len(col)):
            out[y].append(tile)
    left = [[] for _ in range(w)]
    for row in out:
        for x,tile in enumerate(row):
            left[x].append(tile)
    back = [[] for _ in range(h)]
    for col in left:
        for y,tile in enumerate(col):
            back[y].append(tile)
    if tuple(map(len,back)) != shape:
        return None
    # Reading old labels in new order gives the inverse, with identical cycle sizes.
    return tuple(i for row in back for i in row)


def partitions():
    for n in range(2,37):
        records = []
        for shape in shapes(n,n):
            p = turn(shape)
            if p is None:
                records.append(None)
            else:
                sizes = lengths(p)
                records.append([lcm(*sizes),sizes])
        yield dict(n=n,data=records)


def survey():
    yield from census()
    yield from partitions()


if __name__ == '__main__':
    for v in survey():
        print(json.dumps(v,separators=(',',':')))
