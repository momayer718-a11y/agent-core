"""Two partly visible lanes, or two blind rotation lanes plus a shipping lane."""
from collections import deque
from itertools import product
from bench import emit, route
from grip import build, replay
from weave import jobs, paths


def single(job, p, blind):
    """One blind lane X in a two-lane job. Keep X's count and bay use at Y returns."""
    x, y = blind, 1-blind
    length = sum(job[x])+len(job[x])+(p if x else 0)
    end = p if y else 0
    xs = route(job[x], p if x else 0)
    dp = {(0, False): []}
    if length:
        dp[1, True] = [x]
    for size in job[y]:
        later = {}
        for (count, used), prefix in dp.items():
            for taken in range(1, min(size, length-count)+1):
                pos = count+taken
                if not xs[pos]:
                    continue
                segment = [y, x]*taken + [y]*(size+1-taken)
                later[pos, used] = prefix + segment
                if not used and pos < length and xs[pos+1]:
                    later[pos+1, True] = prefix + segment + [x]
        dp = later
    for (count, _), prefix in dp.items():
        need = length-count
        if need <= end:
            return prefix + [y, x]*need + [y]*(end-need)
    return None


def minimum(group, limit):
    """Shortest number of alternating segments. Each separator costs one T."""
    path = route(group)
    goal = len(path)-1, len(path)-1
    tree = {(0, 0): ""}
    todo = deque(tree)
    work = 0
    while todo:
        start = todo.popleft()
        work += 1
        if start == goal:
            return tree[goal], work
        for first in (0, 1):
            pos = list(start)
            moves = ""
            shown = set()
            stable = {(path[pos[0]], path[pos[1]])}
            i = first
            while pos[i] < goal[i]:
                work += 1
                if work > limit:
                    raise RuntimeError("interval budget")
                obs = i, path[pos[1-i]]
                if obs in shown:
                    break
                shown.add(obs)
                pos[i] += 1
                frame = path[pos[0]], path[pos[1]]
                if frame in stable:
                    break
                stable.add(frame)
                moves += str(i)
                dest = tuple(pos)
                if dest not in tree:
                    tree[dest] = tree[start] + ("2" if tree[start] else "") + moves
                    todo.append(dest)
                i = 1-i
    raise AssertionError("no single-step segmentation")


def periodic(size, k):
    """Uniform groups, including a blind T. U=(bay,last), V=(first,bay)."""
    a = size + 1
    pairs, rest = divmod(k-1, 3)
    result = "01"*(a-1) + "02"  # U
    to_v = "01"*(a+1) + "2"
    to_u = "10"*(2*a-1) + "2"
    result += (to_v+to_u)*pairs
    if rest == 2:
        return result + to_v + "10"*(a-1) + "1"
    if rest == 1:
        result += "01"*a + "2"
    return result + "1"


def validate(job, p, mask, word):
    routes = paths(job, p)
    table, collision = build(routes, mask, list(map(int, word)))
    assert not collision, (job, p, mask, word, collision)
    replay(routes, mask, table)


def orders():
    budget, steps = 3_000_000, 500_000
    for k in range(1, 9):
        groups = [(size,)*k for size in range(2, 6)]
        if 2 <= k <= 7:
            groups += [g for g in product((2, 3), repeat=k) if len(set(g)) > 1]
        for g in groups:
            word, work = minimum(g, budget)
            budget -= work
            p = word.count("2")
            job = [g, g, []]
            validate(job, p, 3, word)
            steps -= 2*len(word)
            both = None
            if len(set(g)) == 1:
                both = periodic(g[0], k)
                validate(job, both.count("2"), 7, both)
                steps -= 2*len(both)
            assert min(steps, budget) >= 0
            yield dict(g=g, p=p, expected=(2*k+2)//3, word=word, blindT=both, work=work)


def singles():
    for name, job, p in jobs():
        if name == "again":
            for i in (0, 1):
                seq = single(job, p, i)
                word = None if seq is None else "".join(map(str, seq))
                if word is not None:
                    validate(job, p, 1 << i, word)
                yield dict(job=job, p=p, mask=1 << i, word=word)


if __name__ == "__main__":
    import sys
    emit(singles() if "--single" in sys.argv else orders())
