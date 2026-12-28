"""Certificates for all orders by appending one block to a shorter prefix."""
from fractions import Fraction as Q
from math import comb
from time import process_time
from chute import LOADED, leg, trace, passage, write

LEVELS = (24, 25, 26, 74, 75, 76)


def make_order(word, gaps=None):
    lengths = iter(gaps if gaps is not None else [6]*(1+len(word)))
    distances = [next(lengths)]
    for j in word:
        distances.extend([1]*j + [next(lengths)])
    pos = sum(distances)
    order = []
    for d in distances:
        order.append(pos)
        pos -= d
    return tuple(order)


def components(level):
    b = Q(level, 80)
    toward = 1 if level < 50 else -1
    def run(w, v, d):
        ds, end = leg(w, v, d, b, Q(1, 2), 1)
        return [toward*x for x in ds], end

    first, w = run(Q(0), -1, 12)
    second, reset = run(w, 1, 6)
    assert reset == max(0, 1-Q(3, 2)*b)
    # Remaining five units of the final pause, after a standard block.
    tail = toward * reset**2/(2*b)
    block = []
    start, pieces = reset, []
    for j in range(17):
        last, final = run(start, 1, 6)
        assert final == reset
        block.append(pieces + last)
        more, start = run(start, 1, 1)
        pieces += more
    return first + second, block, tail


def encode(word):
    return '.'.join(map(str, word))


def cells(level, cap):
    prefix, blocks, tail = components(level)
    toward = 1 if level < 50 else -1
    stats = [passage(part)[:3] for part in blocks]
    prefix_net, prefix_low, _ = passage(prefix)[:3]
    # Every path includes the peak within its last block or at its end.
    crest = min(max(0, high-net-tail) for net, low, high in stats[:cap+1])
    # For each total store count, least net with witness, least low with witness.
    dp = {0: (1, (prefix_net, ()), (prefix_low, ()))}
    for r in range(1, 19):
        new = {}
        for n in range(min(cap*r, 16)+1):
            count, nets, lows = 0, [], []
            for j in range(min(n, cap)+1):
                if n-j not in dp:
                    continue
                size, (x, seq), (low, arg) = dp[n-j]
                count += size
                dx, relative, _ = stats[j]
                nets.append((x+dx, seq+(j,)))
                lows.extend([(low, arg+(j,)), (x+relative, seq+(j,))])
            new[n] = count, min(nets), min(lows)
        dp = new
        for n in range(10, 17):
            if n not in dp:
                continue
            size, (x, seq), (low, arg) = dp[n]
            if cap == 16:
                assert size == comb(n+r-1, r-1)
            x += tail
            low, arg = min((low, arg), (x, seq))
            bound = 24*x+crest
            status, witness, out = 'pass', '', ''
            if low <= -6 or x < 0 or bound < 6:
                status = 'open'
                for word in (arg, seq):
                    steps = trace(make_order(word), LOADED, Q(level, 100))
                    event = passage(steps)[4]
                    if toward*event <= 0:
                        status, witness, out = 'fail', encode(word), event
                        break
            yield [level, cap, n, r, size, x, low, crest, bound, status,
                   witness, out, encode(seq), encode(arg)]


def census():
    yield ['level','cap','n','r','count','min_net','min_low','crest','reach_bound',
           'status','example','exit','net_word','low_word']
    for level in LEVELS:
        for cap in (16, 2):
            yield from cells(level, cap)


if __name__ == '__main__':
    start = process_time()
    write('bounds.csv', census())
    print('CPU seconds', process_time()-start)
