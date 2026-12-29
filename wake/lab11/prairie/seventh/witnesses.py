"""Export explicit common clocks and replay them in physical coordinates."""
from collections import deque, Counter
from fork import primary, pair_graph
from clocks import partition
from first import write


def rows(file):
    with open(file) as f:
        next(f)
        for line in f:
            yield line.split()


class World:
    def __init__(self, left, right, p, suppressed):
        a, x = left[1:3]
        b, y = right[1:3]
        self.slopes = [a.translate(str.maketrans('+-', '-+')), b]
        self.rings = [list(x.translate(str.maketrans('01', '10'))), list(y)]
        self.n = len(a)
        self.size = len(a) + len(b)
        self.pos = {'A': p, 'B': 0}
        self.skip = suppressed
        self.charge = 0
        self.crossings = 0
        self.net = [[0]*len(ring) for ring in self.rings]

    def probe(self, who):
        p = self.pos[who]
        self.pos[who] = (p+1) % (self.size + int(who == 'B'))
        if p == self.size:
            x, y = self.rings
            line = x[1] + x[0] + y[0] + y[1]
            if self.skip:
                assert line == '1100'
                self.skip = False
                return 'x'
            if line in ('1100', '0011'):
                self.charge += 1 if line == '1100' else -1
                self.crossings += 1
                x[0], y[0] = y[0], x[0]
                return '+' if line == '1100' else '-'
            return '.'
        side = int(p >= self.n)
        i = p - self.n*side
        ring = self.rings[side]
        n = len(ring)
        j = (i+1) % n
        if who == 'A':
            can = ring[i]+ring[j] == ('10' if self.slopes[side][i] == '+' else '01')
        else:
            window = ring[i-1]+ring[i]+ring[j]+ring[(j+1) % n]
            can = window in ('1100', '0011')
        if can:
            self.net[side][i] += 1 if ring[i] == '1' else -1
            ring[i], ring[j] = ring[j], ring[i]

    def state(self):
        return ('|'.join(''.join(r) for r in self.rings),
                self.pos['A'], self.pos['B'], self.skip)

    def counts(self):
        return (self.crossings, tuple(self.net[0]), tuple(self.net[1]))

    def difference(self, before):
        total = self.crossings - before[0]
        assert total % 2 == 0
        result = [total // 2]
        for ring, old in zip(self.net, before[1:]):
            values = {a-b for a, b in zip(ring, old)}
            assert len(values) == 1 and abs(next(iter(values))) >= total // 2
            result.append(values.pop())
        return result

    def rounds(self, word):
        for digit in word:
            for who in ('AB' if digit == '0' else 'BA'):
                self.probe(who)

    def interval(self, speed, r, rem):
        assert self.pos['B'] == self.size
        event = self.probe('B')
        for slot in range(self.size + 1):
            if speed == 'A':
                for _ in range(r):
                    self.probe('A')
            else:
                if rem == 0:
                    self.probe('A')
                    rem = r
                rem -= 1
            if slot < self.size:
                self.probe('B')
        return event, rem


def paths(roots, edges, winner):
    """One path to a separating cycle from every applicable root."""
    loser = 3-winner
    kept = [(u, v, e[loser]) for e in edges for u, v in [e[:2]]]
    comp, _ = partition(kept, True)
    back = [[] for _ in edges]
    hits = {}
    for u, e in enumerate(edges):
        for digit in (0, 1):
            v = e[digit]
            back[v].append((u, digit))
            if (comp[u] == comp[v] and e[winner+2] & (1 << digit)
                    and not e[loser] & (1 << digit)):
                hits.setdefault(comp[u], (u, digit))
    todo = deque(u for u, _ in hits.values())
    next_step = dict.fromkeys(todo, None)
    while todo:
        v = todo.popleft()
        for u, digit in back[v]:
            if u not in next_step:
                next_step[u] = digit
                todo.append(u)
    tails = {}
    for pos, u in enumerate(roots):
        if u not in next_step:
            continue
        prefix = '0'*(len(roots)//2) + str(pos % 2)
        while next_step[u] is not None:
            digit = next_step[u]
            prefix += str(digit)
            u = edges[u][digit]
        if u not in tails:
            _, digit = hits[comp[u]]
            start = edges[u][digit]
            todo = deque([u])
            choice = {u: None}
            while start not in choice:
                v = todo.popleft()
                for q, which in back[v]:
                    if q not in choice and comp[q] == comp[u] and not (
                            edges[q][loser] & (1 << which)):
                        choice[q] = which
                        todo.append(q)
            loop = str(digit)
            while start != u:
                which = choice[start]
                loop += str(which)
                start = edges[start][which]
            tails[u] = loop
        yield pos, prefix, tails[u]


def pair_result(a, b, p, prefix, loop):
    results = []
    for skip in (False, True):
        w = World(a, b, p, skip)
        w.rounds(prefix)
        state, counts = w.state(), w.counts()
        w.rounds(loop)
        assert state == w.state()
        results += w.difference(counts)
    return results


def code(word):
    return format(int('1'+word, 2), 'x')


def common(initial):
    table = {(int(i), int(j)): flags for i, j, _, _, flags, _ in rows('shared.txt')}
    count = Counter()
    with open('paths.txt', 'x') as f:
        write(f, 'i j p first winner prefixHex cycleHex q0 l0 r0 q1 l1 r1')
        for i, j, rule in primary():
            flags = table[i, j]
            if set(flags) == {'0'}:
                continue
            roots, edges = pair_graph(rule)
            present = [0] * len(roots)
            for winner in (0, 1):
                for pos, word, loop in paths(roots, edges, winner):
                    present[pos] |= 1 << winner
                    ans = pair_result(initial[i-1], initial[j-1], pos//2, word, loop)
                    assert bool(ans[0]) == (winner == 0) and bool(ans[3]) == (winner == 1)
                    write(f, i, j, pos//2, pos % 2, winner, code(word), code(loop), *ans)
                    count[winner] += 1
            assert ''.join(map(str, present)) == flags
    for i, j, p, winner, _, word, loop in rows('loops.txt'):
        print('selected', i, j, p, winner,
              pair_result(initial[int(i)-1], initial[int(j)-1], int(p), word, loop))
    print('shared', count)


def cycle_at_gate(a, b, fast, r, p, rem):
    normal, delayed = [World(a, b, p, skip) for skip in (False, True)]
    normal.pos['B'] = delayed.pos['B'] = normal.size
    history, visited = [], {}
    while True:
        xs, ys = normal.state(), delayed.state()
        key = xs, ys, rem
        if key in visited:
            mu = visited[key]
            before = history[mu]
            net = normal.difference(before[-2]) + delayed.difference(before[-1])
            return mu, len(history)-mu, net, history
        visited[key] = len(history)
        assert xs[1:3] == ys[1:3]
        before = normal.counts(), delayed.counts()
        one, u = normal.interval(fast, r, rem)
        two, v = delayed.interval(fast, r, rem)
        assert u == v
        history.append((len(history), xs[1], rem, xs[0], one, ys[0], two, *before))
        rem = u


def ratios(initial):
    with open('ratepaths.txt', 'x') as out, open('nine.txt', 'x') as small:
        write(out, 'i j fast ratio p rem pre period q0 l0 r0 q1 l1 r1')
        write(small, 'gate A rem normal event0 delayed event1')
        for i, j, fast, r, line in rows('rates.txt'):
            i, j, r = int(i), int(j), int(r)
            for count, flag in enumerate(line):
                if flag not in '12':
                    continue
                p, rem = divmod(count, r if fast == 'B' else 1)
                u, v, net, trace = cycle_at_gate(initial[i-1], initial[j-1], fast, r, p, rem)
                assert bool(net[0]) == (flag == '1') and bool(net[3]) == (flag == '2')
                write(out, i, j, fast, r, p, rem, u, v, *net)
                if (i, j, p, rem, fast, r) == (7, 29, 7, 1, 'B', 5):
                    for row in trace:
                        write(small, *row[:-2])


if __name__ == '__main__':
    initial = list(rows('first.txt'))
    common(initial)
    ratios(initial)
