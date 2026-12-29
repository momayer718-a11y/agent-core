"""Independent chronological check with dated edge records and all-pairs costs."""
from collections import Counter
from functools import cache
from itertools import combinations, permutations, product

from distance import counts
from sand import csv_text


AB = (0, 1)


class Calendar:
    def __init__(self, n, m):
        self.n = n
        self.L = m+1
        self.pairs = tuple(combinations(range(n), 2))
        self.orders = self.pairs[1:]
        self.routes = {}
        self.status = {}

    def cheapest(self, edges):
        if edges in self.routes:
            return self.routes[edges]
        # Floyd-Warshall on the complete graph, keeping all used edges.
        n = self.n
        d = [[(0, ())]*n for _ in range(n)]
        for e in self.pairs:
            i, j = e
            d[i][j] = d[j][i] = (1 if e in edges else n, (e,))
        for k in range(n):
            for i in range(n):
                a, x = d[i][k]
                for j in range(i+1, n):
                    b, y = d[k][j]
                    if a+b < d[i][j][0]:
                        d[i][j] = d[j][i] = (a+b, x+y)
        result = {(i, j): d[i][j][1] for i, j in self.pairs}
        self.routes[edges] = result
        return result

    def measure(self, edges):
        if edges not in self.status:
            # Union components in the graph with edge 01 removed.
            tags = list(range(self.n))
            for i, j in edges:
                if (i, j) != AB:
                    before, after = tags[j], tags[i]
                    tags = [after if v == before else v for v in tags]
            self.status[edges] = tags[0] == tags[1]
        return self.status[edges]

    def advance(self, state, t, pair):
        dated = dict(state)
        if pair is not None:
            route = self.cheapest(tuple(dated))[pair]
            for e in route:
                # Any mark expiring on the return day or later is still there.
                dated[e] = min(self.L, t+self.L)
        return tuple(sorted((e, due) for e, due in dated.items() if due > t))

    def past(self, word, punctual=False):
        old = ()
        for t in range(-2*self.L, 1):
            if t in (-2*self.L, -self.L):
                order = AB
            elif -self.L < t < 0:
                order = word[t+self.L-1]
            elif t == 0 and punctual:
                order = AB
            else:
                order = None
            old = self.advance(old, t, order)
        return old

    def connected(self, state, hide=False):
        edges = tuple(e for e, _ in state)
        return (not hide and AB in edges) or self.measure(edges)


def check_cell(n, m):
    w = Calendar(n, m)
    words = list(product(w.orders, repeat=m))
    W = len(words)
    all_bits = (1 << W)-1
    named = [0, 0, 0]
    for i, word in enumerate(words):
        vertices = {v for edge in word for v in edge}
        named[len(vertices.intersection(AB))] |= 1 << i

    @cache
    def results(state, day):
        if day > m:
            return (int(w.connected(state)), int(w.connected(state)),
                    int(w.connected(state, True)))
        size = len(w.orders)**(m-day)
        ever = final = masked = 0
        for job in reversed(w.orders):
            nxt = w.advance(state, day, job)
            a, b, c = results(nxt, day+1)
            if w.connected(nxt):
                a = (1 << size)-1
            ever, final, masked = (ever << size) | a, (final << size) | b, (masked << size) | c
        return ever, final, masked

    def swap(x):
        return x if x < 2 else 2+(x-1) % (n-2)

    def text(word):
        return ' '.join(f'{i}{j}' for i, j in word)

    empty = results((), 1)[1]
    names = ('unbroken gap ever relapse restored also_punctual also_cleared only_cleared '
             'strict touch0 touch1 touch2 keep_only shift_only both neither').split()
    acc, earliest = Counter(), {}
    for word in words:
        state = w.past(word)
        if w.connected(state):
            masks = [all_bits]
        else:
            ever, kept, alt = results(state, 1)
            assert kept == alt
            masked = results(w.past(word, True), 1)[2]
            modified = tuple(tuple(sorted((swap(i), swap(j)))) for i, j in word)
            shifted = results(w.past(modified), 1)[1]
            strict = kept & ~(masked | empty)
            masks = [0, all_bits, ever, ever ^ kept, kept, kept & masked, kept & empty,
                     empty & ~kept, strict, *(strict & z for z in named), kept & ~shifted,
                     shifted & ~kept, shifted & kept, all_bits ^ (shifted | kept)]
        for tag, b in zip(names, masks):
            acc[tag] += b.bit_count()
            if b and tag not in earliest:
                earliest[tag] = (text(word), text(words[(b & -b).bit_length()-1]))
    results.cache_clear()
    return (n, m, W**2, *(acc[t] for t in names)), [
        (n, m, key, *value) for key, value in sorted(earliest.items())]


def check_first():
    rows, examples = [], []
    for n, m in product((4, 5, 6), (1, 2, 3)):
        row, cases = check_cell(n, m)
        rows.append(row)
        examples.extend(cases)
    return rows, examples


def distant_check(r):
    assert r in (1, 2)
    w = Calendar(4*r+2, 4*r)
    if r == 1:
        # All possible past words, with no advance filtering by shape.
        old_words = product(w.orders, repeat=4)
        future = tuple(combinations(range(2, 6), 2))
        needed = frozenset()
    else:
        # One canonical shape. All orders of its edges. Losing an arm
        # segment cannot be repaired since no order can name its interior.
        needed = frozenset([(0, 2), (2, 3), (0, 4), (4, 5),
                            (1, 6), (6, 7), (1, 8), (8, 9)])
        old_words = permutations(sorted(needed))
        future = tuple(combinations((3, 5, 7, 9), 2))

    @cache
    def advance_count(state, t):
        if needed and not needed.issubset(dict(state)):
            return 0
        if t == w.L:
            return int(w.connected(state))
        return sum(advance_count(w.advance(state, t, job), t+1) for job in future)

    tally = gap = pasts = 0
    for word in old_words:
        pasts += 1
        state = w.past(word)
        if not w.connected(state):
            gap += 1
            tally += advance_count(state, 1)
    advance_count.cache_clear()
    assert tally == counts(r)[0 if r == 1 else 3]
    return r, pasts, gap, len(future)**(4*r), tally


def replay_table():
    return csv_text('r,pasts,gap_pasts,futures_per_past,success',
                    [distant_check(1), distant_check(2)])


if __name__ == '__main__':
    print(check_first()[0])
    print(replay_table())
