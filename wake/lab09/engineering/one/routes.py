"""Offline read paths on small undirected graphs. No use of the grant module."""

from collections import deque
from itertools import combinations, permutations


def bits(mask):
    while mask:
        b = mask & -mask
        yield b.bit_length()-1
        mask -= b


def representatives(n):
    """Smallest mask in each orbit under renaming all vertices except zero."""
    pairs = list(combinations(range(n), 2))
    bit = {edge: 1 << i for i, edge in enumerate(pairs)}
    shifts = []
    for order in permutations(range(1, n)):
        p = (0,)+order
        shifts.append(tuple(bit[tuple(sorted((p[a], p[b])))] for a, b in pairs))
    unseen = bytearray([1]) * (1 << len(pairs))
    for code in range(len(unseen)):
        if not unseen[code]:
            continue
        chosen = list(bits(code))
        orbit = {sum(row[j] for j in chosen) for row in shifts}
        assert min(orbit) == code
        for value in orbit:
            assert unseen[value]
            unseen[value] = 0
        graph = [0]*n
        for j in chosen:
            a, b = pairs[j]
            graph[a] |= 1 << b
            graph[b] |= 1 << a
        if spread(graph, 1, (1 << n)-1) == (1 << n)-1:
            yield code, len(orbit), tuple(graph)


def spread(graph, start, allowed):
    seen = front = start
    while front:
        following = 0
        for v in bits(front):
            following |= graph[v]
        front = following & allowed & ~seen
        seen |= front
    return seen


class Terrain:
    def __init__(self, graph):
        self.n = len(graph)
        self.all = (1 << self.n)-1
        self.adj = [tuple(bits(row)) for row in graph]
        self.largest = [0]*(self.all+1)
        for mask in range(1, self.all+1):
            part = spread(graph, mask & -mask, mask)
            self.largest[mask] = max(part.bit_count(), self.largest[mask ^ part])
        self.reach = [self.all]+[spread(graph, 1, self.all ^ (1 << v)) for v in range(1, self.n)]
        self.prefixes = [r for r in range(1, self.all+1, 2) if self.largest[r] == r.bit_count()]

    def enough(self, read, q):
        return self.largest[self.all ^ read] < q


class Search:
    """A word starts with the current site. A blocked probe costs one extra attempt."""

    def __init__(self, terrain, q):
        self.map = terrain
        self.q = q
        self.saved = {}

    def shortest(self, pos, read, failed):
        key = pos, read, failed
        if key not in self.saved:
            self.saved[key] = self.find(pos, read, failed)
        return self.saved[key]

    def find(self, pos, read, failed, budget=None):
        # With a budget we seek the no-failure branch of a robust strategy.
        # Each first visit must also admit a continuation after a failed step.
        queue = deque([(pos, read, str(pos))])
        visited = {(pos, read)}
        while queue:
            i, mask, word = queue.popleft()
            if self.map.enough(mask, self.q):
                return word
            if budget is not None and len(word) > budget:
                continue
            for j in self.map.adj[i]:
                if failed and j == failed:
                    continue
                after = mask | (1 << j)
                if (j, after) in visited:
                    continue
                if budget is not None and after != mask:
                    backup = self.shortest(i, mask, j)
                    if backup is None or len(word)+len(backup)-1 > budget:
                        continue
                visited.add((j, after))
                queue.append((j, after, word+str(j)))
        return None

    def solve(self):
        n = self.map.n
        fixed = [self.shortest(0, 1, f) for f in range(n)]
        for f, path in enumerate(fixed):
            assert (path is not None) == self.map.enough(self.map.reach[f], self.q)
        if None in fixed:
            return fixed, None, None, None, []
        m = max(map(len, fixed))-1
        lo, hi = m, max(0, 3*m-1)
        while lo < hi:
            mid = (lo+hi)//2
            if self.find(0, 1, 0, mid) is None:
                lo = mid+1
            else:
                hi = mid
        word = self.find(0, 1, 0, hi)
        assert word is not None, (self.map.adj, self.q, hi)
        branches = [""]*n
        read = 1
        cost = len(word)-1
        for t in range(1, len(word)):
            i, j = int(word[t-1]), int(word[t])
            if read & (1 << j):
                continue
            branch = self.shortest(i, read, j)
            assert branch is not None
            cost = max(cost, t+len(branch)-1)
            branches[j] = branch
            read |= 1 << j
        assert cost == hi
        return fixed, m, hi, word, branches[1:]
