"""Repeated writings from all initial states. Compare eventual output sequences."""
from itertools import product
from switches import WORDS, describe, drive, machine

PERIODS = [''.join(w) for k in range(1, 5) for w in product('AB', repeat=k)]


def images(table, words):
    n = len(table)
    functions = [[drive(table, x, w)[0] for x in range(n)] for w in words]
    left = right = set(range(n))
    chain = []
    while True:
        a = {functions[0][x] for x in left}
        b = {functions[1][x] for x in right}
        assert a <= left and b <= right
        if chain and (left, right) == (a, b):
            return chain
        chain.append((a, b))
        left, right = a, b


def signatures(table, period):
    # After N periods, every trajectory lies on a cycle. Two cyclic futures
    # agree forever iff their next N output blocks agree (partition refinement).
    n = len(table)
    jump, colour = zip(*(drive(table, x, period) for x in range(n)))
    length = 1
    while length < n:
        index = {}
        colour = [index.setdefault((colour[i], colour[j]), len(index))
                  for i, j in enumerate(jump)]
        jump = [jump[j] for j in jump]
        length *= 2
    return [colour[j] for j in jump]


def threshold(chain, labels):
    # Once the two images have disjoint labels, all subsequent images do too.
    def works(i):
        a, b = chain[i]
        seen = {labels[x] for x in a}
        return all(labels[y] not in seen for y in b)
    if not works(-1):
        return 0
    lo, hi = 0, len(chain) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if works(mid):
            hi = mid
        else:
            lo = mid + 1
    return hi + 1


def main():
    print('rule n pair stable first_sizes stable_sizes disjoint permanent period',
          *PERIODS)
    for rule in product(range(4), repeat=4):
        for n in range(1, 9):
            table = machine(rule, n)
            if any(None in row for row in table):
                continue
            probes = [signatures(table, w) for w in PERIODS]
            for k, words in enumerate(WORDS):
                chain = images(table, words)
                separate = threshold(chain, range(len(table)))
                levels = [threshold(chain, probe) for probe in probes]
                best = min((h for h in levels if h), default=0)
                word = PERIODS[levels.index(best)] if best else '-'
                assert not best or 0 < separate <= best
                def sizes(i):
                    a, b = chain[i]
                    return ','.join(map(str, (len(a), len(b), len(a & b))))
                print(describe(rule), n, k, len(chain), sizes(0), sizes(-1),
                      separate, best, word, *levels)
        print(end='', flush=True)


if __name__ == '__main__':
    main()
