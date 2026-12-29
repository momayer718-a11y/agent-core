"""Compile restartable controllers for a whitelist of possible totals.

All search is done before execution. No actual shipment count or progress
counter is part of a policy key. See machine.observe for the input format.
"""
from bisect import bisect_right
from machine import compile_table, route


def _numbers(bits):
    while bits:
        low = bits & -bits
        yield low.bit_length()-1
        bits -= low


def _site(x, y):
    return 1 << ((x != 0) + 2*(y != 0))


def _double_dock(x, y):
    return 4 if x == y == 0 else 0


def _options(a, b, i, j):
    """Try only the two alternating ways to finish the rotations."""
    r, s = len(a)-1-i, len(b)-1-j
    if abs(r-s) > 1:
        return
    if not r+s:
        yield ''
        return
    for pattern in ('XY', 'YX'):
        tail = (pattern * ((r+s+1)//2))[:r+s]
        if tail.count('X') != r:
            continue
        u, v = i, j
        hands, empty = set(), {(a[u], b[v])}
        for c in tail:
            key = c, b[v] if c == 'X' else a[u]
            u += c == 'X'
            v += c == 'Y'
            if key in hands or (a[u], b[v]) in empty:
                break
            hands.add(key)
            empty.add((a[u], b[v]))
        else:
            yield tail


def _add_t(tail, positions, extra):
    if not 0 <= extra <= len(positions):
        raise ValueError("not enough distinct sites")
    take = set(positions[:extra])
    return ''.join(c+('T' if t in take else '') for t, c in enumerate(tail))


class Planner:
    """Forward reachability plus a direct terminal test. No cut graph needed.

    H[p] is the largest upper bound when every total starting at p must
    work. E[p] is the bound when p+1 may be omitted. Missing p is infeasible.
    """

    def __init__(self, x, y, limit=2_000_000):
        self.x, self.y = tuple(x), tuple(y)
        for g in (self.x, self.y):
            if not g or any(type(t) is not int or t < 2 for t in g):
                raise ValueError("two nonempty sequences of integers >= 2 required")
        self.m = m = sum(self.x)+len(self.x)
        self.n = n = sum(self.y)+len(self.y)
        if (m+1)*(n+1) > limit:
            raise RuntimeError("grid limit, no verdict")
        self.a, self.b = route(self.x), route(self.y)
        self.H, self.E, self._plain, self._extra = {}, {}, {}, {}
        self._grid = [[{} for _ in range(n+1)] for _ in range(m+1)]
        # Each key holds prior T signatures, last lane, and three flags
        # for X saw Y dock, Y saw X dock, and saw double dock in this layer.
        self._grid[0][0][0, 2, 4] = 1  # bit p means reachable after p T's
        self.states = 0
        for i in range(m+1):
            for j in range(n+1):
                cell = self._grid[i][j]
                if not cell:
                    continue
                # Close the single same-position transition first.
                for state, bits in tuple(cell.items()):
                    child = self._step(i, j, state, 2)
                    if child is not None:
                        cell[child] = cell.get(child, 0) | (bits << 1)
                self.states += len(cell)
                if self.states > limit:
                    raise RuntimeError("state limit, no verdict")
                tails = tuple(_options(self.a, self.b, i, j))
                for state, bits in cell.items():
                    if state[1] == 2 and state[0] and tails:
                        self._finish(i, j, state, bits, tails)
                    for d in (0, 1):
                        child = self._step(i, j, state, d)
                        if child is not None:
                            target = self._grid[i+(d == 0)][j+(d == 1)]
                            target[child] = target.get(child, 0) | bits
        self.feasible = tuple(sorted(self.H))

    def _step(self, i, j, state, d):
        old, last, flags = state
        x, y = self.a[i], self.b[j]
        if d == 2:
            here = _site(x, y)
            if old & here:
                return None
            return old | here, 2, _double_dock(x, y)
        if last == d or (i, j)[d] == (self.m, self.n)[d]:
            return None
        event = (1 << d) if not (y, x)[d] else 0
        event |= _double_dock(self.a[i+(d == 0)], self.b[j+(d == 1)])
        if event & flags:
            return None
        return old & (5, 3)[d], d, flags | event

    def _finish(self, i, j, state, bits, tails):
        for tail in tails:
            old = state[0]
            end = len(tail) - int(bool(tail) and bool(old & 1))
            free = []
            u, v = i, j
            for h, c in enumerate(tail):
                u += c == 'X'
                v += c == 'Y'
                old &= 5 if c == 'X' else 3
                if not old & _site(self.a[u], self.b[v]):
                    free.append(h)
            witness = i, j, state, tail, tuple(free)
            for p in _numbers(bits):
                if p+len(free) > self.H.get(p, -1):
                    self.H[p], self._plain[p] = p+len(free), witness
                if p+end > self.E.get(p, -1):
                    self.E[p], self._extra[p] = p+end, witness

    def _trace(self, i, j, state, count):
        back = []
        while i+j+count:
            d = state[1]
            back.append('XYT'[d])
            i -= d == 0
            j -= d == 1
            count -= d == 2
            state = next(q for q, bits in self._grid[i][j].items()
                         if bits & (1 << count) and self._step(i, j, q, d) == state)
        return ''.join(reversed(back))

    def _validate(self, totals):
        values = tuple(totals)
        if not values or any(type(t) is not int or t not in self.H for t in values):
            raise ValueError("empty list or individually impossible total")
        return tuple(sorted(set(values)))

    def plans(self, totals):
        """One label. Reject the whole request if one table cannot cover it."""
        target = self._validate(totals)
        lo, hi = target[0], target[-1]
        if hi <= self.H[lo]:
            i, j, state, tail, spots = self._plain[lo]
            start = self._trace(i, j, state, lo)
            return {p:start + _add_t(tail, spots, p-lo) for p in target}
        if hi > self.E[lo] or lo+1 in target:
            raise ValueError("one label cannot cover these totals")
        i, j, state, tail, _ = self._extra[lo]
        start = self._trace(i, j, state, lo)
        # In the exceptional case the first step of the shorter order
        # returns to a dock that has already been used to place a T.
        swap = tail[1]+tail[0]+tail[2:]
        return {p:start + (tail if p == lo else _add_t(swap, range(hi-lo), p-lo))
                for p in target}

    def blocks(self, totals):
        """Minimum number of immutable start labels, in increasing order."""
        target = self._validate(totals)
        blocks, pos = [], 0
        while pos < len(target):
            lo = target[pos]
            end = self.H[lo] if pos+1 < len(target) and target[pos+1] == lo+1 else self.E[lo]
            right = bisect_right(target, end, pos)
            blocks.append(target[pos:right])
            pos = right
        return blocks

    def table(self, totals):
        return compile_table(self.x, self.y, self.plans(totals))

    def catalog(self, totals):
        """The dispatcher selects one label. Give only its table to the machine."""
        return [(block, self.table(block)) for block in self.blocks(totals)]
