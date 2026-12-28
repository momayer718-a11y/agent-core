"""Bit sets index codewords, not y. The first x words form the positive set."""
from functools import cache
from itertools import permutations
from csv import writer

bits = (170, 204, 240)


@cache
def tree(pos, pool=255):
    if pos & pool in (0, pool):
        return 0, -1, 0
    choices = []
    for i, b in enumerate(bits):
        yes = pool & b
        if 0 < yes < pool:
            a, _, d = tree(pos, yes)
            c, _, e = tree(pos, pool ^ yes)
            choices.append((pool.bit_count() + a + c, i, 1 + max(d, e)))
    return min(choices)


@cache
def fixed(pos):
    # Each essential coordinate has a pair differing there alone.
    return sum(1 << i for i in range(3) if any(
        (pos >> j ^ pos >> (j ^ (1 << i))) & 1 for j in range(8)))


def rows():
    yield ('code', 'adaptive', 'fixed', 'depth')
    for code in permutations(range(8)):
        pos = a = f = d = 0
        for j in code:
            pos |= 1 << j
            cost, _, depth = tree(pos)
            a += cost
            f += 8 * fixed(pos).bit_count()
            d = max(d, depth)
        yield (''.join(map(str, code)), a, f, d)


def paths(code):
    pos = 0
    for x in range(9):
        if x:
            pos |= 1 << int(code[x-1])
        for y, j in enumerate(map(int, code)):
            pool, trace = 255, []
            while (i := tree(pos, pool)[1]) >= 0:
                reply = j >> i & 1
                trace.append(f'{i}={reply}')
                pool &= bits[i] if reply else ~bits[i]
            yield (code, x, y, ' '.join(trace), fixed(pos), int(bool(pool & pos)))


if __name__ == '__main__':
    data = list(rows())
    with open('first.csv', 'x', newline='') as f:
        writer(f, lineterminator='\n').writerows(data)
    with open('paths.csv', 'x', newline='') as f:
        out = writer(f, lineterminator='\n')
        out.writerow(('code', 'x', 'y', 'trace', 'mask', 'result'))
        for code in sorted({min(data[1:], key=lambda r: r[i])[0] for i in range(3)}):
            out.writerows(paths(code))
