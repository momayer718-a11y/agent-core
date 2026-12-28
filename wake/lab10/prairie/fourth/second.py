"""Use low three bits as object IDs. Complementing bit 3 just swaps branches."""
from itertools import permutations, product
from functools import cache
from csv import writer
from first import bits

queries = bits + (150,)
zero = (0,) * 8


@cache
def frontier(pos, pool, available, hidden):
    if pos & pool in (0, pool):
        return {zero: int(bool(pos & pool))}
    answers = {}
    for i, b in enumerate(queries):
        yes = pool & b
        if not available >> i & 1 or yes in (0, pool):
            continue
        left = available ^ (1 << i)
        lo = frontier(pos, pool ^ yes, left, hidden)
        hi = frontier(pos, yes, left, hidden)
        blank = frontier(pos, pool, left, False) if hidden else {zero: None}
        for a, c, e in product(lo, hi, blank):
            v = tuple(int(pool >> j & 1) + max(a[j]+c[j], e[j]) for j in range(8))
            if any(all(x <= y for x, y in zip(w, v)) for w in answers):
                continue
            for w in list(answers):
                if all(x <= y for x, y in zip(v, w)):
                    del answers[w]
            answers[v] = (i, lo[a], hi[c], blank[e])
    return answers


@cache
def best(pos, fail):
    f = frontier(pos, 255, 15 if fail < 0 else 15 ^ (1 << fail), fail < 0)
    v = min(f, key=sum)
    return sum(v), f[v]


def encode(j, flip):
    return format(j + 8 * ((j.bit_count() & 1) ^ flip), 'x')


def rows():
    yield ('code', 'drop0', 'drop1', 'drop2', 'drop3', 'known', 'hidden')
    for perm in permutations(range(8)):
        pos = 0
        fees = [0]*5
        for j in perm:
            pos |= 1 << j
            for k in range(5):
                fees[k] += best(pos, k if k < 4 else -1)[0]
        for flip in range(2):
            yield (''.join(encode(j, flip) for j in perm), *fees[:4], max(fees[:4]), fees[4])


def paths(code):
    nums = [int(c, 16) for c in code]
    pos = 0
    for x in range(9):
        if x:
            pos |= 1 << (nums[x-1] & 7)
        for y, n in enumerate(nums):
            for fault in range(-1, 4):
                node = best(pos, -1)[1]
                trace = []
                while isinstance(node, tuple):
                    i = node[0]
                    bit = n >> i & 1
                    trace.append(str(i)+'='+('?' if fault == i else str(bit)))
                    node = node[3 if fault == i else 1 + (bit ^ (i == 3 and nums[0].bit_count() % 2))]
                yield (code, x, y, fault, ' '.join(trace), node)


if __name__ == '__main__':
    data = list(rows())
    with open('second.csv', 'x', newline='') as f:
        writer(f, lineterminator='\n').writerows(data)
    with open('faults.csv', 'x', newline='') as f:
        out = writer(f, lineterminator='\n')
        out.writerow(('code', 'x', 'y', 'fault', 'trace', 'result'))
        out.writerows(paths(min(data[1:], key=lambda r: (r[-1], r[0]))[0]))
