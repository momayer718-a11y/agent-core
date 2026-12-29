"""Physical edge lists, local sockets and symbolic comparison of ordinary traces."""
from itertools import product

OUT = -2
HOME = -1


def plug(n, turns):
    # Edge inventory constructed in pairs, before incoming ports are assigned.
    turns = (0, 0, *turns)
    def addr(i, direction):
        return 3 * i + (direction - turns[i]) % 3
    connections = [None] * (6 * n)
    connections[0], connections[3] = (HOME, -1), (OUT, -1)
    ends = []
    for i in range(2 * n):
        ends.append((addr(i, 2), addr((i + 2) % (2 * n), 1)))
    for i in range(2, 2 * n, 2):
        ends.append((addr(i, 0), addr(i + 1, 0)))
    for e, (u, v) in enumerate(ends):
        assert connections[u] is None and connections[v] is None
        connections[u], connections[v] = (v, e), (u, e)
    return connections, ends


class Board:
    def __init__(self, n, chart, wiring):
        self.chart = chart
        self.n = n
        self.connect, self.ends = wiring
        self.size = 1 << (2 * n)
        self.bit = [self.size >> (i + 1) for i in range(2 * n)]
        self.cache = {}

    def trip(self, x, barrier=-1, frozen=0):
        v, visited, route = 0, set(), []
        crossed = 0
        while (v, x) not in visited:
            visited.add((v, x))
            i, entry = divmod(v, 3)
            old = (x // self.bit[i]) % 2
            out = 3 * i + (0 if entry else old + 1)
            if not frozen & self.bit[i]:
                x += (self.chart[entry * 2 + old] - old) * self.bit[i]
            route.append(v)
            j, edge = self.connect[out]
            if j < 0:
                return j, x, tuple(route), crossed
            if edge == barrier:
                v = out
            else:
                crossed |= 1 << edge
                v = j
        return 0, x, tuple(route), crossed

    def free(self, x):
        if x not in self.cache:
            self.cache[x] = self.trip(x)
        return self.cache[x]

    def cycles(self):
        # Delete dead ends, followed by all vertices with no predecessor.
        indegree = [0] * self.size
        for x in range(self.size):
            dest, y, _, _ = self.free(x)
            if dest == OUT:
                indegree[y] += 1
        leaves = [x for x in range(self.size) if not indegree[x]]
        for x in leaves:
            dest, y, _, _ = self.cache[x]
            if dest == OUT:
                indegree[y] -= 1
                if not indegree[y]:
                    leaves.append(y)
        return [x for x in range(self.size) if indegree[x]]

    def settle(self, initial):
        orbit = {}
        x = initial
        while x not in orbit:
            orbit[x] = len(orbit)
            dest, x, _, _ = self.free(x)
            if dest != OUT:
                return dest, None
        return x, orbit[x]

    def screen(self, x):
        # Start the common clean future at the slot *after* the cut.
        # At each switch the first read or constant write decides visibility.
        z = self.free(x)[1]
        u = z
        undecided = self.size - 1
        exposed = p = 0
        while True:
            _, u, route, _ = self.free(u)
            for v in route:
                i, j = divmod(v, 3)
                if j == 0:
                    exposed |= undecided & self.bit[i]
                    undecided &= ~self.bit[i]
                elif self.chart[2*j] == self.chart[2*j+1]:
                    undecided &= ~self.bit[i]
            p += 1
            if u == z:
                break
        return p, z, exposed, undecided

    def seen(self, route):
        return sum(self.bit[i] for i in {v // 3 for v in route})


def classify(board, x, cut, screen):
    p, z, exposed, keep = screen
    _, _, normal, edges = board.free(x)
    dest, a, first, used = board.trip(x, cut)
    if dest != OUT:
        return 'first_back' if dest == HOME else 'first_loop'
    if len(first) <= len(normal):
        return 'shorter' if len(first) < len(normal) else 'level'
    if not (used & ~edges):
        return 'no_new'
    if (a ^ z) & exposed:
        return 'visible'
    y = x ^ ((a ^ z) & keep)
    out, b, second, _ = board.trip(y, cut)
    if out != OUT:
        kind = 'back' if out == HOME else 'loop'
    else:
        kind = ('equal' if len(second) == len(first) else
                'slower' if len(second) > len(first) else 'faster')
    return y, a, first, kind, b, second, out == OUT and not (b ^ z) & exposed


def repeated(board, x, cut, screen):
    p, z, exposed, keep = screen
    differences = {}
    delta = 0
    lengths = []
    while delta not in differences:
        differences[delta] = len(lengths)
        out, b, path, _ = board.trip(x ^ delta, cut)
        if out != OUT:
            return 'back' if out == HOME else 'loop', -1, lengths
        lengths.append(len(path))
        if (b ^ z) & exposed:
            return 'visible', -1, lengths
        delta = (b ^ z) & keep
    return 'cycle', differences[delta], lengths


def judge(board, x, cut, screen, y, a, first, kind, b, second, clean):
    p, z, exposed, keep = screen
    normal = board.free(x)[2]
    diff = y ^ x
    def comparator(x, y):
        u, v = board.trip(x, cut), board.trip(y, cut)
        if u[0] != OUT:
            return 'control_back' if u[0] == HOME else 'control_loop'
        if not (board.free(x)[3] >> cut & 1):
            return 'miss'
        if v[0] != OUT:
            return 'back' if v[0] == HOME else 'loop'
        return 'fast' if len(v[2]) < len(u[2]) else 'slow' if len(v[2]) > len(u[2]) else 'same'
    phase = []
    u = x
    for _ in range(p):
        phase.append(comparator(u, u ^ diff))
        u = board.free(u)[1]
    end, mu, lengths = repeated(board, x, cut, screen)
    positions = [w for w in board.bit if w & diff]
    exact, gain, altered = [], [], []
    for flags in product((0, 1), repeat=len(positions)):
        change = sum(b * flag for b, flag in zip(positions, flags))
        if not change:
            continue
        if comparator(x, x ^ change) == 'fast':
            gain.append(change)
            if board.trip(x ^ change, cut)[2] == second:
                exact.append(change)
        out, state, path, _ = board.trip(x, cut, change)
        if out != OUT or path != first:
            result = 'path'
        elif (state ^ z) & exposed:
            result = 'visible'
        elif not (state ^ z) & keep:
            result = 'reset'
        else:
            changed = x ^ ((state ^ z) & keep)
            other = board.trip(changed, cut)
            if other[0] == OUT and other[2] == first:
                result = 'old_path'
            else:
                result = comparator(x, changed)
        altered.append((change, result))
    fewest = min(k.bit_count() for k in exact)
    minimal = sorted(k for k in exact if k.bit_count() == fewest)
    revoked = [comparator(x, y ^ k) for k in minimal]
    def fmt(seq):
        return ','.join(map(str, seq))
    return [x, cut, p, len(normal), a, y, end, mu, fmt(lengths),
            fmt(phase), phase[0], 0, diff, z ^ a, board.seen(first), board.seen(normal),
            board.seen(board.ends[cut]), fmt(minimal), fmt(revoked), fmt(sorted(gain)),
            fmt(str(c) + '=' + k for c, k in sorted(altered))]
