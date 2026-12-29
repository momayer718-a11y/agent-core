"""Synchronous point updates, cycle tests and the path prediction."""
from heapq import heappop, heappush
from common import bits, graph


def tick(near, x):
    groups = [0, 0, 0]
    for i, q in enumerate(x):
        groups[q] |= 1 << i
    return tuple((q+1) % 3 if near[i] & groups[(q+1) % 3] else q
                 for i, q in enumerate(x))


def arrows(near, x):
    return tuple(sum(1 << j for j in bits(row) if (x[j]-x[i]) % 3 == 1)
                 for i, row in enumerate(near))


def cyclic_edges(out):
    """Keep an arc just if its head can reach its tail."""
    reach = list(out)
    for j in range(len(out)):
        flag = 1 << j
        back = reach[j]
        for i, values in enumerate(reach):
            if values & flag:
                reach[i] |= back
    return tuple(sum(1 << j for j in bits(row) if reach[j] & (1 << i))
                 for i, row in enumerate(out))


def delta(a, b):
    return (b-a+1) % 3-1


def flat(near, x):
    """Zero sum on every circuit is equivalent to a single-valued height."""
    placed = {}
    for root in range(len(x)):
        if root in placed:
            continue
        placed[root] = 0
        stack = [root]
        while stack:
            i = stack.pop()
            for j in bits(near[i]):
                value = placed[i] + delta(x[i], x[j])
                if j not in placed:
                    placed[j] = value
                    stack.append(j)
                elif placed[j] != value:
                    return False
    return True


def delays(near, x, seeds):
    """Distances to a zero-cost cycle. Connected graphs with at least one seed."""
    n = len(x)
    assert seeds
    dist = [2*n+1]*n
    queue = []
    for i in seeds:
        dist[i] = 0
        heappush(queue, (0, i))
    while queue:
        d, j = heappop(queue)
        if d != dist[j]:
            continue
        for i in bits(near[j]):
            candidate = d+1-delta(x[i], x[j])
            if candidate < dist[i]:
                dist[i] = candidate
                heappush(queue, (candidate, i))
    assert max(dist) < 2*n
    return dist


def starting_time(near, x, dist):
    """Longest walk with cost strictly less than the source distance."""
    choices = [[(j, 1-delta(x[i], x[j])) for j in bits(row | (1 << i))]
               for i, row in enumerate(near)]
    memo = [dict() for _ in near]
    pending = set()

    def length(i, budget):
        assert 0 <= budget < dist[i]
        if budget in memo[i]:
            return memo[i][budget]
        assert (i, budget) not in pending
        pending.add((i, budget))
        answer = 0
        for j, fee in choices[i]:
            if fee <= budget:
                answer = max(answer, 1+length(j, budget-fee))
        memo[i][budget] = answer
        pending.remove((i, budget))
        return answer

    # Fill cheaper levels first. Only zero-cost paths remain in each recursion.
    for b in range(max(dist)):
        for i, bound in enumerate(dist):
            if bound > b:
                length(i, b)
    return max((1+memo[i][d-1] for i, d in enumerate(dist) if d), default=0)


def bridge(k, length):
    """Triangle, k edges from vertex zero to z, then a nearly saturated circuit."""
    z = k+2
    n = z+length
    path = [0]+list(range(3, z+1))
    edges = [(0, 1), (1, 2), (2, 0), *zip(path, path[1:])]
    edges.extend((i, i+1) for i in range(z, n-1))
    edges.append((n-1, z))
    color = (0, 1, 2) + tuple(j % 3 for j in range(1, k+length))
    assert len(color) == n and color[-1] == color[z]
    return graph(n, edges), color
