"""Exact recovery decisions for unequal rotation sequences.

Nodes are the moments immediately after T, plus a root. Each edge is a
legal X/Y segment ending in another T. Counts refer to complete transports.
"""
from collections import defaultdict
from machine import route, compile_table


def indices(bits):
    while bits:
        bit = bits & -bits
        yield bit.bit_length()-1
        bits ^= bit


def segments(a, b, i, j):
    """Nonempty legal segments, and the empty segment for stopping.

    With strict alternation, only a dock can be seen twice by a given
    grip and only a double dock can recur in the empty-hand observations.
    A bit in keep survives as long as its two cells can still occur.
    """
    def site(u, v):
        return 1 << (bool(a[u]) + 2*bool(b[v]))

    yield '', i, j, 15, site(i, j), ()
    for d in (0, 1):
        u, v = i, j
        double = site(i, j) == 1
        seen_dock = [False, False]
        keep = 15
        word, candidates = '', []
        while True:
            if not (b[v], a[u])[d]:
                if seen_dock[d]:
                    break
                seen_dock[d] = True
            u += d == 0
            v += d == 1
            if u >= len(a) or v >= len(b):
                break
            keep &= (5, 3)[d]
            now = site(u, v)
            if now == 1:
                if double:
                    break
                double = True
            candidates.append(keep & now)
            word += 'XY'[d]
            yield word, u, v, keep, now, tuple(candidates)
            d = 1-d


class Cuts:
    """Compute all known-total and one-lamp contracts without a formula.

    H requires every count from left through right. I uses one alternating
    finish and inserts shipments. E requires only the endpoints. G permits
    omission of left+1, N requires left+1 but no other intermediate point.
    Unavailable lower endpoints have None for every upper endpoint.
    """

    def __init__(self, x, y, limit=2_000_000):
        self.x, self.y = tuple(x), tuple(y)
        if not self.x or not self.y:
            raise ValueError("two nonempty rotation sequences required")
        a, b = route(self.x), route(self.y)
        m, n = len(a)-1, len(b)-1
        self.size = m+n
        self.root = (0, 0, 0)
        self.reach = {self.root:1}
        self.arcs = {}
        self.back = defaultdict(list)
        self.stops = {}
        layers = [[] for _ in range(m+n+1)]
        layers[0].append(self.root)
        order = []
        self.states = 0

        def spend():
            self.states += 1
            if self.states > limit:
                raise RuntimeError("state limit, no verdict")

        def link(z, word, target):
            if target not in self.reach:
                spend()
                self.reach[target] = 0
                layers[target[0]+target[1]].append(target)
            self.reach[target] |= self.reach[z] << 1
            self.arcs[z].append((target, word))
            self.back[target].append((z, word))

        # The only zero-distance edge is a T at the very beginning.
        spend()
        for layer in layers:
            for z in layer:
                i, j, old = z
                order.append(z)
                self.arcs[z], self.stops[z] = [], []
                for word, u, v, keep, now, tests in segments(a, b, i, j):
                    if u == m and v == n:
                        insert = tuple(h for h, test in enumerate(tests) if not (test & old))
                        self.stops[z].append((word, insert))
                    if old & keep & now:
                        continue
                    link(z, word+'T', (u, v, (old & keep) | now))

        # R is a geometric comparison, even at unreachable positions.
        self.radius = 0
        for i in range(m+1):
            for j in range(n+1):
                spend()
                if abs((m-i)-(n-j)) <= 1:
                    for w, u, v, *_ in segments(a, b, i, j):
                        if (u, v) == (m, n):
                            self.radius = max(self.radius, len(w))

        self.right = {key:[None]*(m+n+2) for key in 'HIEGN'}
        self.origin = {key:{} for key in self.right}
        self.ends = [0]*(m+n+2)
        self.tail = {}
        self.chain = {}
        self.jump = {}
        for z in reversed(order):
            # tail is a bit set of all suffix T counts. chain is the
            # largest number of T's for which every cut can end the order.
            stop = self.stops[z]
            tail = int(bool(stop))
            after, gap, nxt = -1, 0, 0
            for child, _ in self.arcs[z]:
                tail |= self.tail[child] << 1
                if self.chain[child] >= 0:
                    after = max(after, 1+self.chain[child])
                    nxt = max(nxt, self.tail[child].bit_length())
                if self.jump[child] >= 1:
                    gap = max(gap, 1+self.jump[child])
            self.tail[z] = tail
            self.jump[z] = after
            self.chain[z] = max(0, after) if stop else -1
            if not stop:
                continue
            spans = dict(H=self.chain[z], I=max(len(t) for _, t in stop),
                         E=tail.bit_length()-1, G=gap, N=nxt)
            for left in indices(self.reach[z]):
                self.ends[left] |= tail << left
                for key, length in spans.items():
                    value = self.right[key][left]
                    if value is None or value < left+length:
                        self.right[key][left] = left+length
                        self.origin[key][left] = z
        self.feasible = list(indices(self.tail[self.root]))

    def _prefix(self, z, count):
        out = []
        while count:
            count -= 1
            z, part = next((q, s) for q, s in self.back[z] if self.reach[q] & (1 << count))
            out.append(part)
        assert z == self.root
        return ''.join(reversed(out))

    def plans(self, left, mode='H', right=None):
        """Witness family for an interval, endpoint pair or skipped second point.

        For E and N the method constructs a maximizing witness. H, G and I
        also allow truncation to an earlier endpoint (G omits left+1).
        """
        if mode not in self.right or left not in self.origin[mode]:
            raise ValueError("no such starting count or mode")
        bound = self.right[mode][left]
        if right is None:
            right = bound
        if not left <= right <= bound or (mode in 'EN' and right != bound):
            raise ValueError("requested endpoint not available for this mode")
        if mode == 'G' and right == left+1:
            raise ValueError("the skipped total cannot be the endpoint")
        z = self.origin[mode][left]
        text = self._prefix(z, left)
        plans = {}
        if mode == 'I':
            base, good = max(self.stops[z], key=lambda pair:len(pair[1]))
            for count in range(left, right+1):
                use = set(good[:count-left])
                plans[count] = text+''.join(c+('T' if h in use else '') for h, c in enumerate(base))
            return plans
        for t in range(left, right+1):
            required = (t in (left, right) or mode == 'H' or
                        (mode == 'G' and t != left+1) or (mode == 'N' and t == left+1))
            if required:
                plans[t] = text+self.stops[z][0][0]
            if t == right:
                break
            remaining = right-t-1

            def allows(child):
                if mode in 'EN':
                    return ((mode == 'E' or t != left or bool(self.stops[child])) and
                            self.tail[child] & (1 << remaining))
                if mode == 'G' and t == left:
                    return self.jump[child] >= remaining
                return self.chain[child] >= remaining

            z, part = next((q, s) for q, s in self.arcs[z] if allows(q))
            text += part
        return plans

    def table(self, left, right):
        return compile_table(self.x, self.y, self.plans(left, 'H', right))
