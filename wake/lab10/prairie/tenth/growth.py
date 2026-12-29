"""One initial strip. Each new cart returns its strip by weight alone."""
from collections import Counter
from itertools import product
from hook import write


def least(word):
    return (word+word).index(word, 1)


def sources(max_n):
    for n in range(1, max_n+1):
        for bits in product('01', repeat=n):
            word = ''.join(bits)
            for start in '01':
                yield n, word, least(word), start


def back(x, empty, rule):
    if not empty:
        return x
    y = '1' if x == '0' else '0'
    if rule == 'copy':
        return x+y
    if rule == 'reverse':
        return y+x
    if rule == 'flip':
        return y
    raise ValueError(rule)


def fit(queue, tape, p, t):
    # Observer only. Turning off both writing and growth now.
    n = len(queue)
    if n % p:
        return False
    i = t % p
    return queue == (tape[:p]*(1+n//p))[i:i+n]


def run(tape, seed, rule, cap=128):
    p, n = least(tape), len(tape)
    queue = seed
    seen = {}
    misses = last = 0
    over = -1
    for t in range(100001):
        length = len(queue)
        if over < 0 and length > p:
            over = t
        if fit(queue, tape, p, t):
            assert t == last
            return 'fit', length, int(length == p), t, misses, last, over, 0, 0
        if length >= cap or t == 100000:
            return ('size' if length >= cap else 'ticks', length, 0, t,
                    misses, -1, over, 0, 0)
        i = t % n
        if rule == 'flip':
            state = i, queue
            if state in seen:
                begin, count = seen[state]
                return ('cycle', length, 0, t, misses, -1, over, t-begin,
                        misses-count)
            seen[state] = t, misses
        x = queue[0]
        empty = x != tape[i]
        if empty:
            misses += 1
            last = t+1
        queue = queue[1:]+back(x, empty, rule)
    raise RuntimeError('stop guard failed')


HEADER = ('n,tape,p,seed,rule,status,length,shortest,ticks,misses,clean_from,'
          'first_over,cycle,cycle_misses')
RULES = 'copy', 'reverse', 'flip'


def sweep():
    rows = [(n, w, p, s, r, *run(w, s, r))
            for n, w, p, s in sources(10) for r in RULES]
    assert len(rows) == 3*4092
    return [('growth', HEADER, rows)]


if __name__ == '__main__':
    tables = sweep()
    write(tables)
    for rule in RULES:
        rows = [u for u in tables[0][2] if u[4] == rule]
        print(rule, Counter((u[5], u[7], u[2] == 1) for u in rows))
        print('max ticks', max(rows, key=lambda u: u[8]))
        fitted = [u for u in rows if u[5] == 'fit']
        print('max length', max(fitted, key=lambda u: u[6]))
        for status in ['size', 'fit', 'cycle']:
            print(status, next((u for u in rows if u[5] == status and
                                u[2] > 1 and u[11] > 0), None))
