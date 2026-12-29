"""The two synchronized worlds. A slot contains edges last used on one date."""
from collections import Counter
from itertools import combinations


def table(header, rows):
    return header+'\n'+''.join(','.join(map(str, row))+'\n' for row in rows)


def bits(mask):
    while mask:
        x = mask & -mask
        yield x
        mask -= x


class Tracks:
    def __init__(self, n, m):
        self.n, self.m = n, m
        self.edges = {1 << i: e for i, e in enumerate(combinations(range(n), 2))}
        self.index = {e: b for b, e in self.edges.items()}
        self.jobs = tuple(self.edges)[1:]
        self.empty = (0,)*(m+1)
        self.paths, self.reach = {}, {}
        self.moves = {}

    def parse(self, word):
        return tuple(self.index[tuple(map(int, t))] for t in word.split())

    def show(self, word):
        return ' '.join(str(a)+str(b) for a, b in map(self.edges.get, word))

    def prepare(self, g):
        if g in self.paths:
            return
        adj = [[] for _ in range(self.n)]
        for b in bits(g):
            i, j = self.edges[b]
            adj[i].append((j, b))
            adj[j].append((i, b))
        paths = {u: (u, self.n) for u in self.edges}
        paths[0] = (0, 0)
        reach = 0
        for root in range(self.n-1):
            todo = [(root, -1, 0)]
            seen = set()
            while todo:
                v, parent, route = todo.pop()
                assert v not in seen
                seen.add(v)
                if v > root:
                    z = self.index[root, v]
                    reach |= z
                    paths[z] = route, route.bit_count()
                for nxt, bit in adj[v]:
                    if nxt != parent:
                        todo.append((nxt, v, route | bit))
        self.paths[g], self.reach[g] = paths, reach

    def connected(self, state):
        mask = sum(state)
        self.prepare(mask)
        return self.reach[mask]

    def step(self, state, job):
        key = state, job
        if key not in self.moves:
            g = sum(state)
            self.prepare(g)
            used, cost = self.paths[g][job]
            nxt = tuple(age & ~used for age in state[1:])+(used,)
            self.moves[key] = nxt, used, cost
        return self.moves[key]

    def run(self, state, word):
        log = []
        for job in word:
            state, route, cost = self.step(state, job)
            log.append((state, route, cost))
        return state, log

    def first(self, past, future):
        # On -L the successor refreshed the opener's 01, so no earlier
        # record can still matter when the first block of strangers starts.
        before, _ = self.run(self.empty[:-1]+(1,), past)
        upset = self.step(before, 0)[0]
        if self.connected(upset) & 1:
            return 'unbroken', None
        a, x = self.run(upset, future)
        if not self.connected(a) & 1:
            return 'unrecovered', None
        blank = self.run(self.empty, future)[0]
        if self.connected(blank) & 1:
            return 'fresh_enough', None
        b, y = self.run(self.step(before, 1)[0], future)
        assert sum(b) & 1
        self.prepare(sum(b) & ~1)
        assert not self.reach[sum(b) & ~1] & 1
        return 'strict', (a, b, x, y)

    def rematch(self, first, middle, future):
        a, b, x, y = first
        c, u = self.run(a, (1,)+middle)
        d, v = self.run(b, (1,)+middle)
        assert self.connected(c) & self.connected(d) & 1
        gate = 1
        if self.connected(c) == self.connected(d):
            gate += 1
            if [r[2] for r in u[1:]] == [r[2] for r in v[1:]]:
                gate += 1
                if sum(c) == sum(d):
                    gate += 1
        same = int(all(i[1] == j[1] for i, j in zip(u[1:], v[1:])))
        _, a2 = self.run(c, (0,)+future)
        _, b2 = self.run(d, (0,)+future)
        for state in (c, d):
            _, normal = self.run(state, (1,)+future)
            assert all(self.connected(r[0]) & 1 for r in normal)
        ac, bc = ([self.connected(r[0]) for r in seq] for seq in (a2, b2))
        ta, tb = time(ac), time(bc)
        loss = sum((j & ~i & ~1).bit_count() for i, j in zip(ac, bc))
        gain = sum((i & ~j & ~1).bit_count() for i, j in zip(ac, bc))
        split = ((x, y), (u[:1], v[:1]), (u[1:], v[1:]), (a2[1:], b2[1:]))
        bills = tuple(z for xx, yy in split for z in bill(xx, yy))
        return gate, same, ta, tb, loss, gain, *bills


def bill(x, y):
    delta = [a[2]-b[2] for a, b in zip(x, y, strict=True)]
    return sum(max(v, 0) for v in delta), sum(max(-v, 0) for v in delta)


def time(masks):
    return max((i+1 for i, value in enumerate(masks) if not value & 1), default=0)


def representatives(world, length):
    # Name new external vertices in order. If an order introduces two, the
    # smaller label is named first. Multiplicities restore all labeled words.
    options = {}
    for nxt in range(2, world.n+1):
        choices = []
        free = world.n-nxt
        for b in world.jobs:
            u, v = world.edges[b]
            if v < nxt:
                choices.append((b, nxt, 1))
            elif u < nxt and v == nxt:
                choices.append((b, nxt+1, free))
            elif (u, v) == (nxt, nxt+1):
                choices.append((b, nxt+2, free*(free-1)//2))
        options[nxt] = choices

    def generate(word, nxt, count):
        if len(word) == length:
            yield word, count
        else:
            for b, new, mult in options[nxt]:
                yield from generate(word+(b,), new, count*mult)
    yield from generate((), 2, 1)


METRICS = ('cases,same_routes,other_loss_cases,other_gain_cases,loss_days,gain_days,'
           'first_more,first_less,return_more,return_less,routine_more,routine_less,'
           'second_more,second_less')


def entry(record):
    gate, same, ta, tb, loss, gain, *bills = record
    return (1, same, int(loss > 0), int(gain > 0), loss, gain, *bills)


def effect(a, b):
    return 'better' if a < b else 'worse' if a > b else 'equal'


def summarize(n, m):
    world = Tracks(n, m)
    hist = Counter()
    by_time, groups, witnesses = {}, {}, {}
    for word, wt in representatives(world, 2*m):
        p, f = word[:m], word[m:]
        tag, first = world.first(p, f)
        hist[tag] += wt
        if tag != 'strict':
            continue
        rec = world.rematch(first, p, f)
        gate, same, ta, tb, loss = rec[:5]
        row = entry(rec)
        change = effect(ta, tb)
        for g in range(1, gate+1):
            for acc, key in ((by_time, (g, ta, tb)), (groups, (g, change))):
                values = acc.setdefault(key, [0]*len(row))
                for i, x in enumerate(row):
                    values[i] += wt*x
            flags = [change]
            if ta == 0 < tb:
                flags.append('protected')
            if ta < tb and not loss:
                flags.append('better_no_loss')
            for label in flags:
                witnesses.setdefault((g, label), (world.show(p), world.show(f), *rec))
    total = len(world.jobs)**(2*m)
    assert sum(hist.values()) == total
    summary = (n, m, total, *(hist[k] for k in ('unbroken', 'unrecovered', 'fresh_enough', 'strict')))
    joint = [(n, m, *k, *v) for k, v in sorted(by_time.items())]
    results = [(n, m, g, change, *groups.get((g, change), [0]*14))
               for g in range(1, 5) for change in ('better', 'equal', 'worse')]
    cases = [(n, m, *k, *v) for k, v in sorted(witnesses.items())]
    return summary, joint, results, cases


def census():
    cells, joint, groups, examples = [], [], [], []
    for n in (4, 5, 6):
        for m in (2, 3):
            h, j, g, e = summarize(n, m)
            cells.append(h)
            joint.extend(j)
            groups.extend(g)
            examples.extend(e)
    return {
        'first.csv': table('n,m,total,unbroken,unrecovered,fresh_enough,strict', cells),
        'times.csv': table('n,m,gate,experienced,control,'+METRICS, joint),
        'effects.csv': table('n,m,gate,effect,'+METRICS, groups),
        'examples.csv': table('n,m,gate,event,P,F,deepest,same_routes,experienced,control,'
                              +METRICS.split('other_gain_cases,')[1], examples)}


if __name__ == '__main__':
    for name, data in census().items():
        print(name)
        print(data, end='')
