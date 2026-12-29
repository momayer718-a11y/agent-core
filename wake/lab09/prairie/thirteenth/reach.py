"""State graphs in relative colors. Point zero is subtracted after every step."""
from heapq import heapify, heappop, heappush
from common import bits, code, graph, listed, new, table
from phase import tick, delta, flat


def winding(x, n):
    total = sum(delta(x[i], x[(i+1) % n]) for i in range(n))
    assert total % 3 == 0
    return total//3


def colors(idx, size):
    return (0,)+tuple(idx//3**j % 3 for j in range(size-1))


def shifts(idx, x):
    """Two subset-sum lists. If site 0 moves, decrement the complement."""
    up, down = [idx], [idx]
    power = 1
    for v in x[1:]:
        u = power if v < 2 else -2*power
        d = -power if v > 0 else 2*power
        up += [a+u for a in up]
        down += [b+d for b in down]
        power *= 3
    return up, down


def ring_edges(n):
    return [(i, (i+1) % n) for i in range(n)]


def unbacked(x, n):
    return sum(1 << j for j in range(n)
               if (x[j]+1) % 3 not in (x[(j-1) % n], x[(j+1) % n]))


def ideal(n):
    size = 3**(n-1)
    x = [colors(i, n) for i in range(size)]
    w = [winding(v, n) for v in x]
    start = [i for i in range(size) if w[i] == 0]
    dist = [size]*size
    once = [size]*(n//3+1)
    heap = [(0, i) for i in start]
    for i in start:
        dist[i] = 0
    count = arcs = 0
    last = (1 << (n-1))-1
    while heap:
        spent, i = heappop(heap)
        if dist[i] != spent:
            continue
        count += 1
        up, down = shifts(i, x[i])
        cost = unbacked(x[i], n)
        for mask in range(1 << n):
            j = down[last ^ (mask >> 1)] if mask & 1 else up[mask >> 1]
            add = (cost & mask).bit_count()
            if w[i] == 0 and w[j] >= 0 and add < once[w[j]]:
                once[w[j]] = add
            if spent + add < dist[j]:
                dist[j] = spent+add
                heappush(heap, (dist[j], j))
            arcs += 1
    assert count == size and arcs == size*(1 << n)
    for goal in range(n//3+1):
        many = min(d for d, label in zip(dist, w) if label == goal)
        predicted = max(0, 4*goal-n)
        yield (n, size, len(start), arcs, goal, once[goal], many,
               predicted, (predicted+1)//2, int(once[goal] != predicted or many != (predicted+1)//2))


def replay(n, history, target, near):
    """Select actual retained edges rather than directly editing states."""
    path = []
    while history[target] is not None:
        prev, action = history[target]
        path.append((action, target))
        target = prev
    x = colors(target, n+1)
    assert flat(near, x)
    yield n, 0, code(x), 0, "", 0, 0
    total = 0
    for t, (action, to) in enumerate(reversed(path), 1):
        keep = []
        for i in bits(action):
            j = next(j for j in bits(near[i]) if (x[j]-x[i]) % 3 == 1)
            keep.append((i, j))
        y = tick(graph(n+1, keep), x)
        assert action == sum(1 << j for j in range(n+1) if y[j] != x[j])
        assert colors(to, n+1) == tuple((value-y[0]) % 3 for value in y)
        total += (action & unbacked(x, n)).bit_count()
        yield n, t, code(y), action, listed(f"{i}-{j}" for i, j in keep), total, winding(y, n)
        x = y


def leaf(n):
    size = 3**n
    near = graph(n+1, ring_edges(n)+[(0, n)])
    x = [colors(i, n+1) for i in range(size)]
    w = [winding(v, n) for v in x]
    start = [i for i in range(size) if w[i] == 0]
    infinity = (size+1, size+1)
    dist = [infinity]*size
    history = [None]*size
    heap = [(0, 0, i) for i in start]
    for i in start:
        dist[i] = (0, 0)
    count = arcs = 0
    last = (1 << n)-1
    while heap:
        price, steps, i = heappop(heap)
        if dist[i] != (price, steps):
            continue
        count += 1
        state = x[i]
        enabled = sum(1 << v for v, row in enumerate(near)
                      if any(state[j] == (state[v]+1) % 3 for j in bits(row)))
        up, down = shifts(i, state)
        unpaid = unbacked(state, n) & 1
        mask = enabled
        while True:
            j = down[last ^ (mask >> 1)] if mask & 1 else up[mask >> 1]
            trial = price + (mask & unpaid), steps+1
            if trial < dist[j]:
                dist[j] = trial
                heappush(heap, (*trial, j))
                history[j] = i, mask
            arcs += 1
            if not mask:
                break
            mask = (mask-1) & enabled
    states = []
    for i, value in enumerate(dist):
        old, how = history[i] if history[i] is not None else (None, None)
        paid, time = value if value != infinity else (None, None)
        states.append((n, i, w[i], int(value != infinity), paid, time, old, how))
    reached = [j for j in range(size) if w[j] == n//3 and dist[j] != infinity]
    target = min(reached, key=lambda j: (*dist[j], j)) if reached else None
    trace = list(replay(n, history, target, near)) if reached else []
    if trace:
        assert (trace[-1][-2], trace[-1][1]) == dist[target] and trace[-1][-1] == n//3
    assert count == sum(r[3] for r in states)
    paid, time = dist[target] if reached else (None, None)
    return (n, size, len(start), count, arcs, len(reached), paid, time), states, trace


def ideal_output():
    return {"ideal.csv": table("n states dormant arcs w one many expected_one expected_many error",
                               (row for n in range(3, 10) for row in ideal(n)))}


def leaf_output():
    sums, values, paths = [], [], []
    for n in (3, 6, 9):
        summary, states, trace = leaf(n)
        sums.append(summary)
        values.extend(states)
        paths.extend(trace)
    return {
        "reuse.csv": table("n states dormant reached arcs full_positive min_S moves", sums),
        "reuse_states.csv": table("n idx w reached S steps parent action", values),
        "reuse_paths.csv": table("n tick color action keep cumulative_S w", paths),
    }


if __name__ == "__main__":
    new(ideal_output())
