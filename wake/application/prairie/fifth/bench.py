"""Exhaustive generator. Phase numbers 0,+,1,- run cyclically from 0 to 3."""
from collections import deque
from itertools import product
from hashlib import sha256
import json
import sys


def edge(n, mask):
    def moves(s):
        for i in range(n):
            k = 2*i
            phase = (s >> k) & 3
            if not (phase & 1):
                left = s >> (2*((i-1) % n)) & 2
                right = s >> (2*((i+1) % n)) & 2
                if (not phase and (left or right)) or (phase and not left):
                    continue
                if i < 2:
                    other = (s >> (2*(1-i))) & 3
                    bit = phase + (other >> 1) if i == 0 else (other & 2) + (phase >> 1)
                    if other & 1 and mask >> bit & 1:
                        continue
            yield s ^ ((1 if not phase & 1 else 3) << k)
    return moves


def local(wire):
    n = len(wire)
    gates = []
    for i in range(n):
        l = 2*((i-1) % n)
        r = 2*((i+1) % n)
        lamps = (2 << l) | (2 << r)
        watch = ((wire[i-1] in 'BL') << l) | ((wire[i] in 'BR') << r)
        gates.append((2*i, lamps | watch, 2 << l))

    def moves(s):
        for k, blocked, left in gates:
            phase = (s >> k) & 3
            if phase & 1:
                yield s ^ (3 << k)
            elif (s & left if phase else not (s & blocked)):
                yield s ^ (1 << k)
    return moves


def valid(s, n):
    lamps = [(s >> (2*i)) & 3 for i in range(n)]
    return all((not lamps[i-1] if lamps[i] else lamps[i-1] or lamps[(i+1) % n])
               for i in range(n))


def show(s, n):
    return ''.join('0+1-'[s >> (2*i) & 3] for i in range(n))


def witness(graph, degree, parent, label):
    # Every remaining vertex has a remaining predecessor. Walk backwards to a cycle.
    pred = {}
    for s in graph:
        if degree[s]:
            for t in graph[s]:
                if degree[t]:
                    pred[t] = s
    path, seen = [], {}
    s = next(iter(pred))
    while s not in seen:
        seen[s] = len(path)
        path.append(s)
        s = pred[s]
    loop = [s] + path[:seen[s]:-1] + [s]
    prefix = [s]
    while parent[s] is not None:
        s = parent[s]
        prefix.append(s)
    return [label(t) for t in reversed(prefix)], [label(t) for t in loop]


def measure(n, moves, dirty=False, trace=True):
    cap = 4**n
    odd = (cap-1)//3
    parent = {s: None for s in range(cap) if dirty or not s & odd}
    queue = deque(parent)
    graph, degree = {}, [0]*cap
    edges = bad = mobile = 0
    while queue:
        s = queue.popleft()
        adj = graph[s] = list(moves(s))
        edges += len(adj)
        if not s & odd:
            good = valid(s, n)
            bad += int(not adj and not good)
            mobile += int(bool(adj) and bool(good))
        elif not adj:
            bad += 1
        for t in adj:
            degree[t] += 1
            if t not in parent:
                parent[t] = s
                queue.append(t)

    # Presence bit distinguishes a sink from an unreachable state.
    signature = bytearray(2*cap)
    for s, adj in graph.items():
        enabled = 1 << n
        for t in adj:
            enabled |= 1 << (((s ^ t).bit_length()-1)//2)
        signature[2*s] = enabled & 255
        signature[2*s+1] = enabled >> 8
    result = topology(graph, degree, parent, lambda t: show(t, n), trace)
    out = dict(states=len(graph), edges=edges, bad=bad, mobile=mobile,
               longest=result.pop("longest"), sha256=sha256(signature).hexdigest(), **result)
    return out


def topology(graph, degree, parent, label, trace=True):
    queue = deque()
    for s in graph:
        if not degree[s]:
            queue.append(s)
    height = [0]*len(degree)
    removed = 0
    while queue:
        s = queue.popleft()
        removed += 1
        for t in graph[s]:
            degree[t] -= 1
            height[t] = max(height[t], height[s]+1)
            if not degree[t]:
                queue.append(t)
    cyclic = removed != len(graph)
    out = dict(longest=-1 if cyclic else max(height))
    if cyclic and trace:
        out['prefix'], out['cycle'] = witness(graph, degree, parent, label)
    return out


def generate(section):
    if section == 'edge':
        for n in range(3, 9):
            for mask in range(16):
                yield dict(n=n, mask=mask, **measure(n, edge(n, mask)))
    elif section == 'wire':
        for n in range(3, 9):
            configs = (map(''.join, product('.RLB', repeat=n)) if n <= 5 else
                       ['R'*n, 'L'*n, '.'*n, 'B'+'.'*(n-1)])
            for wire in configs:
                for dirty in (False, True):
                    predict = 'B' in wire or (not dirty and wire == 'R'*n)
                    yield dict(n=n, wire=wire, dirty=dirty, predict=predict,
                               **measure(n, local(wire), dirty))
    else:
        raise ValueError(section)


if __name__ == '__main__':
    for row in generate(sys.argv[1]):
        print(json.dumps(row, separators=(',', ':')))
