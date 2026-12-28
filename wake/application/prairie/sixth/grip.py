"""A restart table for individual picks and puts, possibly with blind lanes."""
from bench import emit
from weave import forecast, jobs, paths, weave


def signature(active, holes, mask):
    """active = -1 if empty-handed. Addresses are (lane, local slot)."""
    if active >= 0 and mask >> active & 1:
        return active, tuple(sorted(x for x in holes if x[0] != active))
    return active, tuple(sorted(holes))


def build(routes, mask, word):
    indices = [0] * len(routes)
    holes = [(i, 0) for i in range(len(routes))]
    table, stamps = {}, {}

    def add(obs, action):
        if obs in stamps:
            return [stamps[obs], len(table)]
        stamps[obs] = len(table)
        table[obs] = action

    for i in word:
        indices[i] += 1
        source = i, routes[i][indices[i]]
        clash = add(signature(-1, holes, mask), ("pick", source))
        if clash:
            return None, clash
        clash = add(signature(i, holes + [source], mask), ("put", holes[i]))
        if clash:
            return None, clash
        holes[i] = source
    assert indices == [len(r)-1 for r in routes]
    clash = add(signature(-1, holes, mask), None)
    return (None, clash) if clash else (table, None)


def replay(routes, mask, table):
    cells = {(i, v) for i, path in enumerate(routes) for v in path}
    actual = {c: c for c in cells if c[1]}
    target = actual.copy()
    for i, path in enumerate(routes):
        for a, b in zip(path, path[1:]):
            target[i, a] = target.pop((i, b))
    hand, active = None, -1
    for tick in range(len(table)):
        action = table[signature(active, cells.difference(actual), mask)]
        if action is None:
            assert tick == len(table)-1 and hand is None and actual == target
            return
        kind, loc = action
        if kind == "pick":
            assert hand is None and loc in actual
            hand = actual.pop(loc)
            active = loc[0]
        else:
            assert kind == "put" and hand is not None and loc not in actual
            assert active == loc[0]
            actual[loc] = hand
            hand, active = None, -1
    raise AssertionError("no stop")


def capacity(job, p):
    sizes = [len(g)+sum(g) for g in job]
    sizes[-1] += p
    room = []
    for i in range(len(job)):
        rest = job[:i] + job[i+1:]
        loss = forecast(rest, 0 if i == len(job)-1 else p)[2] if rest else 0
        room.append(1 + sum(sizes) - sizes[i] - loss)
    return sizes, room


def search(routes, mask, limit):
    """Concrete DFS. Save actual hand-empty and hand-full views along the path."""
    visited = set()
    holes = [(i, 0) for i in range(len(routes))]
    counts = [0] * len(routes)
    length = sum(len(path)-1 for path in routes)
    states = 0

    def visit(depth):
        nonlocal states
        states += 1
        if states > limit:
            raise RuntimeError("search budget exhausted")
        view = signature(-1, holes, mask)
        if view in visited:
            return None
        if depth == length:
            return []
        visited.add(view)
        for i, path in enumerate(routes):
            offset = counts[i] + 1
            if offset == len(path):
                continue
            src = i, path[offset]
            carried = signature(i, holes+[src], mask)
            if carried in visited:
                continue
            visited.add(carried)
            before = holes[i]
            counts[i], holes[i] = offset, src
            suffix = visit(depth+1)
            if suffix is not None:
                return [i]+suffix
            counts[i], holes[i] = offset-1, before
            visited.remove(carried)
        visited.remove(view)
        return None

    result = visit(0)
    return result, states


def solve(job, p, mask, limit=20_000_000):
    """Return a controller or None. The search budget never means rejection."""
    if mask < 0 or mask >= 1 << len(job):
        raise ValueError("unknown lane")
    routes = paths(job, p)
    direct = weave(job, p)
    sizes, room = capacity(job, p)
    fits = forecast(job, p)[2] == 0 and all(
        a <= b or not mask >> i & 1 for i, (a, b) in enumerate(zip(sizes, room)))
    table, collision = build(routes, mask, direct)
    states = 0
    if table is not None:
        word = direct
    elif fits:
        word, states = search(routes, mask, limit)
        if word is not None:
            table, problem = build(routes, mask, word)
            assert problem is None
    else:
        word = None
    if table is not None:
        replay(routes, mask, table)
    return table, dict(room=room, fits=fits, clash=collision, states=states,
                       word=None if word is None else "".join(map(str, word)))


def rows():
    state_budget = 20_000_000
    steps = 1_800_000
    for name in ("again", "all3", "all4"):
        for series, job, p in jobs():
            if series != name:
                continue
            for mask in range(1 << len(job)):
                table, report = solve(job, p, mask, state_budget)
                state_budget -= report["states"]
                if table is not None:
                    steps -= len(table)-1
                assert min(state_budget, steps) >= 0
                yield dict(job=job, p=p, mask=mask, **report)


if __name__ == "__main__":
    emit(rows())
