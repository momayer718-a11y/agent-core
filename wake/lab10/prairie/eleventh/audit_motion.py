"""Event audit for the first three experiments.

Project both instruments forward as if no band were to break. Compare the
whole waveforms. Jump to the first disagreement or latch release, whichever
comes first, and rebuild the forecasts. This code uses no physical state log.
"""
from csv import reader
from functools import lru_cache
from math import gcd, lcm
from pathlib import Path


ROOT = Path(__file__).resolve().parent
WIDTH = 144
FULL = (1 << WIDTH)-1


def check(ok, detail):
    if not ok:
        raise AssertionError(detail)


def read(name):
    with (ROOT/(name+'.csv')).open(encoding='ascii') as f:
        data = reader(f)
        next(data)
        yield from data


def same(row, expected):
    check(row == list(map(str, expected)), (row, expected))


def base(word):
    return next(i for i in range(1, len(word)+1)
                if word[:i]*(len(word)//i) == word)


def cams(min_n, max_n, canonical=False):
    for n in range(min_n, max_n+1):
        for num in range(2**n):
            w = f'{num:0{n}b}'
            if base(w) == n and (not canonical or w == min(phases(w))):
                yield w


@lru_cache(7000)
def phases(w):
    return tuple((w+w)[i:i+len(w)] for i in range(len(w)))


def fill(w):
    return int((w*(1+WIDTH//len(w)))[:WIDTH], 2)


@lru_cache(32000)
def projected(x, position, speed):
    n = len(x)
    span = n//gcd(speed, n)
    w = ''.join(x[(position+d*speed) % n] for d in range(span))
    return fill(w), span, base(w)


@lru_cache(32000)
def external(word, offset):
    return fill(word[offset:]+word[:offset])


def jump(x, env, h, mode, extended=False):
    n = len(x)
    t = q = brakes = last = 0
    bent = x[0] if mode == 'armed' else None
    linked = list(range(len(env)))
    times = [-1]*len(env)
    motion = mode in ('armed', 'bend')
    while t < 100000:
        nominal = mode if type(mode) == int else h+len(linked)
        wave, steps, smallest = projected(x, q, nominal)
        if bent is None:
            edge = 0
        else:
            edge = (wave ^ (FULL if bent == '1' else 0)).bit_length()
        first, lost = edge, []
        for i in linked:
            y = env[i]
            when = (wave ^ external(y, t % len(y))).bit_length()
            if when > first:
                first, lost = when, [i]
            elif when and when == first:
                lost.append(i)
        if first == 0:
            if extended:
                clock = lcm(steps, *(len(w) for w in env))
                return t, clock, -1 if linked else last, linked, times
            return (-sum(1 << i for i in linked) if linked else last,
                    smallest, brakes)
        delay = WIDTH-first
        t += delay
        q = (q+nominal*delay) % n
        if lost:
            last = t+1
            for i in lost:
                times[i] = t
                linked.remove(i)
            if motion:
                bent = x[q]
            if mode == 'now':
                advance = 0
                brakes += 1
            elif mode == 'late' or type(mode) == int:
                advance = nominal
            else:
                advance = h+len(linked)
        else:
            check(edge == first and motion, (edge, first, mode))
            advance, bent = 0, None
            brakes += 1
        q = (q+advance) % n
        t += 1
    raise RuntimeError('time limit')


def as_code(w):
    return 2**len(w)+int(w, 2)


def independently_check():
    # The bound on a pair of periods is at most 12*12. A first difference
    # cannot be hidden after a whole joint period of unchanged motion.
    original = read('contacts')
    copied = read('brake_same')
    all_x = list(cams(1, 12))
    all_y = list(cams(1, 9, True))
    modes = 'plain', 'bend', 'now', 'armed'
    for x in all_x:
        env = phases(x)
        for tag, mode in zip(('live','one','two','late'), ('plain',1,2,'late')):
            t, clock, cleared, active, drops = jump(x, env, 1, mode, True)
            a = [j for j in drops if j >= 0]
            same(next(original), [len(x), x, tag, t, clock, cleared, len(set(a)),
                                  max(a, default=-1), ' '.join(map(str, active)),
                                  1+len(active), 1, ' '.join(map(str, drops))])
        if len(x) > 1:
            record = [as_code(x)]*2
            for mode in modes:
                record.extend(jump(x, env, 1, mode))
            same(next(copied), record)
    check(next(original, None) is None and next(copied, None) is None, 'row count')
    pairs = match = 0
    for h in range(1, 5):
        second = read('pairs'+str(h))
        third = read('brake_mix'+str(h))
        planted = read('brake_match'+str(h))
        for x in all_x[2:]:
            if len(x) <= 9:
                for y in all_y:
                    index = [as_code(x), as_code(y)]
                    control = index.copy()
                    live = index.copy()
                    env = phases(y)
                    for mode in (*modes, h+1, 1):
                        result, p, stops = jump(x, env, h, mode)
                        if mode in modes:
                            live.extend((result, p, stops))
                        if mode == 'plain' or type(mode) == int:
                            control.extend((result if result > 0 else -(-result).bit_length(), p))
                    same(next(second), control)
                    same(next(third), live)
                    pairs += 1
            for r in (1, 2, 3):
                w = (x*(h+r))[::h+r]
                env = (w,)*r
                extra = env+('10'[int(x[0])],)
                record = [as_code(x), r]
                for mode in modes:
                    record.extend(jump(x, env, h, mode))
                for mode in modes[:2]:
                    record.extend(jump(x, extra, h, mode))
                same(next(planted), record)
                match += 1
        for f in (second, third, planted):
            check(next(f, None) is None, 'unexpected row')
    counts = len(all_x), pairs, match
    check(counts == (8032, 494792, 96360), counts)
    return counts


if __name__ == '__main__':
    print(independently_check())
