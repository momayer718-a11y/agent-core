"""Exact minimum numbers of active holding ticks, not elapsed time."""
from collections import deque
import json
from timing import pull


def vector(k, m):
    if k == 1:
        yield (m,)
    else:
        for x in range(m+1):
            for tail in vector(k-1, m-x):
                yield (x,)+tail


def rot(x, j):
    return x[j:]+x[:j]


def rep(x):
    return min(rot(x, i) for i in range(len(x)))


def program(x):
    k, m = len(x), sum(x)
    peak = x.index(max(x))
    out = [peak]*m
    for j in range(k-1, 0, -1):
        pos = (peak+j) % k
        out.extend([pos]*x[pos])
    return tuple(out)


def replay(v, commands):
    for i in commands:
        v = pull(v, i)
    return v


def transitions(index, k):
    # Union of the images of each nonzero bit. Group eight inputs at a time.
    steps = []
    for i in range(k):
        one = [1 << index[pull(v, i)] for v in index]
        blocks = []
        for start in range(0, len(index), 8):
            tab = [0]
            for val in one[start:start+8]:
                tab += [x | val for x in tab]
            blocks.append(tab)
        steps.append(blocks)
    return steps


def search(k, m):
    states = list(vector(k, m))
    index = {x: j for j, x in enumerate(states)}
    keys = [rep(x) for x in states]
    orbits = {r: 0 for r in keys}
    for j, a in enumerate(keys):
        orbits[a] |= 1 << j
    steps = transitions(index, k)
    root = (1 << len(states))-1
    todo = deque([(root, ())])
    seen = {root}
    rhythms, exact = {}, {}
    clipped = False
    while todo:
        mask, word = todo.popleft()
        lowest = (mask & -mask).bit_length()-1
        target = keys[lowest]
        if mask & ~orbits[target] == 0:
            rhythms.setdefault(target, word)
            if mask.bit_count() == 1 and target not in exact:
                d = next(j for j in range(k) if rot(states[lowest], j) == target)
                exact[target] = tuple((i-d) % k for i in word)
        if len(exact) == len(orbits):
            break
        for i, blocks in enumerate(steps):
            out, bits = 0, mask
            for tab in blocks:
                out |= tab[bits & 255]
                bits >>= 8
                if bits == 0:
                    break
            if out not in seen:
                if len(seen) >= 2_000_000:
                    clipped = True
                    todo.clear()
                    break
                todo.append((out, word+(i,)))
                seen.add(out)
    for target in sorted(orbits):
        construction = program(target)
        failures = sum(replay(v, construction) != target for v in states)
        if target in exact and any(replay(v, exact[target]) != target for v in states):
            raise ValueError(('phase', target))
        if target in rhythms and any(rep(replay(v, rhythms[target])) != target for v in states):
            raise ValueError(('orbit', target))
        yield dict(k=k, m=m, ordered=len(states), classes=len(orbits), visited=len(seen),
                   clipped=clipped, target=target, phase=exact.get(target),
                   rhythm=rhythms.get(target), construction=construction, failures=failures,
                   no_action=len(orbits) == 1, pile=target[-1] == m)


def sizes():
    for k in range(2, 7):
        for m in (range(1, 6) if k < 6 else range(2, 5)):
            yield k, m


if __name__ == '__main__':
    for k, m in sizes():
        for row in search(k, m):
            print(json.dumps(row, separators=(',', ':')))
