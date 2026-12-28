"""Independent replay: one hexadecimal digit per cell, count including the center."""
from itertools import product
from collections import Counter


def digit_engine(w):
    shift = 4*w
    low = ((1 << (w*shift))-1)//15

    def advance(x):
        row = (x << 4) + x + (x >> 4)
        n = (row << shift) + row + (row >> shift)
        a, b, c = n, n >> 1, n >> 2
        # Counts 8 and 9 cannot look like 3 or 4 modulo eight.
        return ((a & b & ~c) | (x & c & ~(a | b))) & low

    def encode(points):
        return sum(1 << (4*((r+w//2)*w+c+w//2)) for r, c in points)

    def read(x):
        out = []
        while x:
            i = (x & -x).bit_length()//4
            u, v = divmod(i, w)
            out.append((u-w//2, v-w//2))
            x &= x-1
        return tuple(out)
    return advance, encode, read


def direct(s):
    hits = Counter((r+i, c+j) for r, c in s for i in (-1, 0, 1) for j in (-1, 0, 1))
    return {(r, c) for (r, c), n in hits.items() if n == 3 or (n == 4 and (r, c) in s)}


def normalize(points):
    a, b = map(min, zip(*points))
    return tuple(sorted((r-a, c-b) for r, c in points))


def patterns():
    shapes = {'block': {tuple(product(range(2), repeat=2))},
              'blinker': {((0, 0), (0, 1), (0, 2)), ((0, 0), (1, 0), (2, 0))},
              'glider': set()}
    s = {(0, 1), (1, 2), (2, 0), (2, 1), (2, 2)}
    for _ in range(4):
        for _ in range(4):
            shapes['glider'].add(normalize(s))
            shapes['glider'].add(normalize([(c, r) for r, c in s]))
            s = {(c, -r) for r, c in s}
        s = direct(s)
    assert len(shapes['glider']) == 16
    return shapes


def points(s, w):
    return tuple(divmod(i, w) for i in range(4*w) if (s >> i) & 1)


def full(w):
    # Center the 4 x w initial rectangle inside a 32 x 32 padded board.
    advance, encode, read = digit_engine(32)
    lookup = {shape: k for k, group in patterns().items() for shape in group}
    bits = [encode([(i//w-2, i%w-2)]) for i in range(4*w)]
    half = 1 << (2*w)
    def build(seq):
        acc = [0]
        for b in seq:
            acc += [val | b for val in acc]
        return acc
    lo, hi = build(bits[:2*w]), build(bits[2*w:])
    final = {}
    for i, h in enumerate(hi):
        for j, l in enumerate(lo):
            x = h | l
            for _ in range(6):
                y = advance(advance(x))
                if y == x:
                    break
                x = y
            if x.bit_count() in (3, 4, 5):
                coords = read(x)
                label = lookup.get(normalize(coords))
                if label:
                    final[i*half+j] = label, tuple((u+2, v+2) for u, v in coords)
    return final
