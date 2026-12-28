"""Bit i is row-major site i. All observations are after synchronous updates."""
import json
from random import Random

FULL = (1 << 256) - 1
LEFT = FULL // 65535
RIGHT = LEFT << 15


def step(x):
    west = (x & ~LEFT) >> 1
    east = (x & ~RIGHT) << 1
    a = b = c = 0
    for n in (west, east, x >> 16, x << 16, west >> 16, west << 16,
              east >> 16, east << 16):
        carry = a & n
        a ^= n
        c |= b & carry  # saturating flag for at least four
        b ^= carry
    return FULL & b & ~c & (a | x)


def sites(x):
    while x:
        i = (x & -x).bit_length() - 1
        yield i
        x ^= 1 << i


def run(seed, update=step):
    rng = Random(seed)

    def pulse():
        return sum(1 << i for i in range(256) if not rng.randrange(4))

    def frames(start, count):
        history = [start]
        for _ in range(count):
            history.append(update(history[-1]))
        return history

    early = frames(pulse(), 80)
    late = frames(early[-1] | pulse(), 120)
    x, y = late[-1], late[-2]
    mask = x ^ y
    old = early[-1]
    for state in late:
        old &= state
    row = dict(seed=seed, static=len(set(early[-9:])) == 1,
               alternating=bool(mask and late[-9:] == [x, y]*4 + [x]),
               early=hex(early[-1]), end=hex(x), prev=hex(y), old=list(sites(old)),
               kept=[], mismatch=[], stopped={})
    if not (row['static'] and row['alternating'] and old):
        return row

    def test(start, hole):
        path = frames(start, 24)
        tail = [v & mask for v in path[17:]]
        ok = tail in ([x & mask, y & mask]*4, [y & mask, x & mask]*4)
        return ok, not any(tail), all(not v & hole for v in path)

    if not test(x, 0)[0]:
        raise ValueError(seed)
    for i in row['old']:
        hole = 1 << i
        cut = x ^ hole
        if cut | hole != x or not test(cut | hole, hole)[0]:
            raise ValueError((seed, i))
        ok, dead, _ = test(cut, hole)
        if not dead:
            row['kept' if ok else 'mismatch'].append(i)
            continue
        fixes = {'absent': [], 'regrew': []}
        for j in sites(FULL ^ x):
            restored, _, absent = test(cut | (1 << j), hole)
            if restored:
                fixes['absent' if absent else 'regrew'].append(j)
        row['stopped'][str(i)] = fixes
    return row


def encode(row):
    return json.dumps(row, separators=(',', ':')) + '\n'


if __name__ == '__main__':
    for seed in range(7200, 8200):
        print(encode(run(seed)), end='')
