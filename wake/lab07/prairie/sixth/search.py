"""Product search. A one bit means present. Each edge is one whole rain tick."""
from collections import deque
from film import write


def masks(w, h):
    col = [sum(1 << i for i in range(x, w*h, w)) for x in range(w)]
    row = [(2**w-1) << (w*y) for y in range(h)]
    split = []
    for i in range(w*h):
        piece = row[i//w]
        split.append((piece & ((1 << i)-1), piece & -(2 << i)))
    return col, row, split


def rain(m, col, split, x, r):
    a = m & col[x]
    if not a:
        return m
    b = a & -a
    c = m & split[b.bit_length()-1][r]
    if c:
        b |= c & -c if r else 1 << (c.bit_length()-1)
    return m ^ b


def trial(w, h, x0, budget):
    col, row, split = masks(w, h)
    target = (row[-1] | row[-2]) & col[x0]
    full = (1 << (w*h))-1
    start = (full-1, full)
    q = deque([(start, '')])
    seen = {start}
    by_depth = []
    n = 0
    def result(state, word):
        return [w, h, x0, state, word, n, by_depth, len(seen)]
    while q:
        (a, b), prefix = q.popleft()
        for k in range(2*w):
            if n == budget:
                return result('limit', None)
            if len(by_depth) == len(prefix):
                by_depth.append([0, 0, 0])
            bins = by_depth[-1]
            bins[0] += 1
            n += 1
            u = rain(a, col, split, k//2, k%2)
            if u & (row[-1] | row[-2]) != row[-1] | row[-2]:
                continue
            bins[1] += 1
            v = rain(b, col, split, k//2, k%2)
            if (u, v) in seen:
                continue
            seen.add((u, v))
            bins[2] += 1
            new = prefix + str(k)
            if v & target != target and all(u & r != r for r in row[:-2]):
                return result('found', new)
            q.append(((u, v), new))
    return result('no', None)


def search():
    left = 1500000
    for w in (3, 4):
        for h in range(3, 7):
            for x in range(1, w-1):
                rec = trial(w, h, x, left)
                yield rec
                left -= rec[5]
                if not left:
                    return


if __name__ == '__main__':
    write(search())
