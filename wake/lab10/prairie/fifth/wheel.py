"""Finite machines. The count is used only by the judge."""
from collections import deque
from heapq import heappop, heappush
import csv

START = 0x3c  # q XOR x
DEPTH = 10


def bit(table, i):
    return (table >> i) & 1


def motion(key, mode='live'):
    # Physical state = 2*r+q. In blind mode d is a separate outer layer.
    b, u = divmod(key, 256)
    edges = []
    for state in range(12 if mode == 'blind' else 6):
        d, s = divmod(state, 6)
        r, q = divmod(s, 2)
        f = int(r == 0) if mode not in (0, 1) else mode
        pair = []
        for x in (0, 1):
            i = 4*q + 2*x + f
            hold = bit(b, i)
            nd = 0
            if mode == 'blind':
                j = 2*d + x
                hold, nd = bit(b >> 4, j), bit(b, j)
            elif mode == 'free':
                hold = 0
            nr = 1-hold if mode == 'delay' else (r+1-hold) % 3
            pair.append(nd*6 + 2*nr + bit(u, i))
        edges.append(pair)
    return edges


def check(edges, start=1, modulus=4):
    paths = {(start, 0): ''}
    todo = deque(paths)
    while todo:
        s, k = todo.popleft()
        w = paths[s, k]
        if (s & 1) != (k == 0):
            return w, paths
        for x, t in enumerate(edges[s]):
            p = t, (k+x) % modulus
            if p not in paths:
                paths[p] = w + str(x)
                todo.append(p)
    return None, paths


def vector(edges):
    # Full binary tree, breadth by recursion: root, 0-subtree, 1-subtree.
    values = [i & 1 for i in range(len(edges))]
    width = 1
    for _ in range(DEPTH):
        values = [(i & 1) | (values[a] << 1) | (values[b] << (width+1))
                  for i, (a, b) in enumerate(edges)]
        width = 2*width+1
    return values[1]


def target():
    def build(k, n):
        if not n:
            return int(k == 0)
        return (int(k == 0) | (build(k, n-1) << 1)
                | (build((k+1) % 4, n-1) << (1 << n)))
    return build(0, DEPTH)


def intervention(key, paths):
    # Flip a single physical movement, leaving q update untouched.
    b = key >> 8
    e = motion(key)
    rows = []
    for (s, k), w in paths.items():
        r, q = divmod(s, 2)
        f = int(r == 0)
        for x in (0, 1):
            i = 4*q+2*x+f
            hold = bit(b, i)
            t = e[s][x]
            alt = 2*((r+hold) % 3) + (t & 1)
            suffix, _ = check_from(e, alt, (k+x) % 4)
            def varies(mask):
                return any(4*(a & 1)+2*y+int(a < 2) == i ^ mask
                           for a, _ in paths for y in (0, 1)) and bit(b, i ^ mask) != hold
            rows.append((f'{key:04x}', w, r, q, x, f, hold, t//2, t & 1,
                         int(varies(1)), int(varies(2)), suffix or '-'))
    return rows


def check_from(e, s, k):
    todo = deque([(s, k, '')])
    seen = set()
    while todo:
        a, c, w = todo.popleft()
        if (a, c) in seen:
            continue
        seen.add((a, c))
        if (a & 1) != (c == 0):
            return w, seen
        for x in (0, 1):
            todo.append((e[a][x], (c+x) % 4, w+str(x)))
    return None, seen


def landscape(scores, goals, strict):
    dist = {START: (0, 0)}
    prev = {}
    heap = [(0, 0, START)]
    while heap:
        loss, size, v = heappop(heap)
        if dist[v] != (loss, size):
            continue
        if v in goals:
            path = [v]
            while path[-1] != START:
                path.append(prev[path[-1]])
            return path[::-1]
        for i in range(16):
            t = v ^ (1 << i)
            if strict and scores[t] <= scores[v]:
                continue
            price = loss + max(0, scores[v]-scores[t]), size+1
            if t not in dist or price < dist[t]:
                dist[t], prev[t] = price, v
                heappush(heap, (*price, t))
    return []


def first():
    truth = target()
    scores, examples, goals = [], [], set()
    census = [('key','score','error','blind_error','b_ignores_mark')]
    controls = [('key','dark','light','free','delay')]
    flips = [('key','prefix','phase','q','x','flash','hold','next_phase',
              'next_q','flash_changes_hold','x_changes_hold','flip_error_suffix')]
    for key in range(65536):
        e = motion(key)
        error, paths = check(e)
        blind, _ = check(motion(key, 'blind'))
        score = 2047 - (vector(e) ^ truth).bit_count()
        examples.append(error or '-')
        scores.append(score)
        b = key >> 8
        census.append((f'{key:04x}', score, error or '-', blind or '-',
                       int((b ^ (b >> 1)) & 85 == 0)))
        if error is None:
            goals.add(key)
            controls.append((f'{key:04x}', *(check(motion(key, m))[0] or '-'
                                            for m in (0, 1, 'free', 'delay'))))
            flips.extend(intervention(key, paths))
    routes = [('rule','step','key','score','error')]
    for rule in ('strict','min_loss'):
        path = landscape(scores, goals, rule == 'strict')
        if not path:
            routes.append((rule, '-', '-', '-', '-'))
        for j, n in enumerate(path):
            routes.append((rule, j, f'{n:04x}', scores[n], examples[n]))
    return {'census.csv': census, 'controls.csv': controls,
            'flips.csv': flips, 'routes.csv': routes}


def write(data):
    for name, rows in data.items():
        with open(name, 'x', newline='') as file:
            csv.writer(file, lineterminator='\n').writerows(rows)


if __name__ == '__main__':
    write(first())
