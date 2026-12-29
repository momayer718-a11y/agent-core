"""Count all known-total schedules by moving forward one whole transport."""
from functools import cache
from itertools import product
import json
from machine import route, compile_table, replay


def spectrum(x, y, mode='all', budget=30_000_000):
    """Number by T count and a witness generator. No feasibility formula."""
    a, b = route(x), route(y)
    m, n = len(a) - 1, len(b) - 1
    if mode not in ('all', 'beat', 'full'):
        raise ValueError(mode)
    # At a given progress vector, the only old X holes that may recur
    # are the dock and the current hole. Similarly for Y. Represent
    # the four combinations by four bits, in order 00, x0, 0y, xy.
    def mark(i, j):
        return 1 << (bool(a[i]) + 2 * bool(b[j]))

    # cuts are prior T grabs. empty, gx and gy belong to the current
    # T layer. seen, if requested, covers the projection without T.
    root = (0, 0, 0, 1, 0, 0, int(mode == 'full'))

    def edges(i, j, cuts, empty, gx, gy, seen):
        here = mark(i, j)
        if not cuts & here:
            yield 'T', (i, j, cuts | here, here, 0, 0, seen)
        for axis in (0, 1):
            if mode == 'beat' and (i + j) % 2 != axis:
                continue
            if axis == 0:
                other = 1 << bool(b[j])
                if i == m or gx & other:
                    continue
                u, v, keep, sx, sy = i + 1, j, 5, gx | other, gy & 1
            else:
                other = 1 << bool(a[i])
                if j == n or gy & other:
                    continue
                u, v, keep, sx, sy = i, j + 1, 3, gx & 1, gy | other
            new = mark(u, v)
            if empty & keep & new:
                continue
            past = 0
            if mode == 'full':
                if seen & keep & new and (u, v) != (m, n):
                    continue
                past = (seen & keep) | new
            yield 'XY'[axis], (u, v, cuts & keep, (empty & keep) | new, sx, sy, past)

    states = 0

    @cache
    def counts(s):
        nonlocal states
        states += 1
        if states > budget:
            raise RuntimeError("state limit, not an infeasibility verdict")
        result = [int(s[:2] == (m, n))]
        for letter, child in edges(*s):
            offset = int(letter == 'T')
            values = counts(child)
            if len(values) + offset > len(result):
                result.extend([0] * (len(values) + offset - len(result)))
            for p, count in enumerate(values):
                result[p + offset] += count
        return tuple(result)

    answer = counts(root)

    def sample(p):
        if not 0 <= p < len(answer) or not answer[p]:
            return None
        s, word = root, []
        while s[:2] != (m, n) or p:
            for letter, child in edges(*s):
                target = p - (letter == 'T')
                options = counts(child)
                if 0 <= target < len(options) and options[target]:
                    word.append(letter)
                    s, p = child, target
                    break
            else:
                raise AssertionError("missing witness")
        return ''.join(word)

    values = list(answer) + [0] * (m + n + 2 - len(answer))
    return values, sample, states, counts.cache_clear


def fixed_order(groups, minimum_word):
    """Add one shipment at each still unused visible pair, one by one."""
    path = route(groups)
    i = j = 0
    positions, selected, letters = {(0, 0): 0}, set(), []
    for c in minimum_word:
        if c == 'T':
            key = path[i], path[j]
            if key in selected:
                raise AssertionError("repeated T")
            selected.add(key)
        else:
            i += c == 'X'
            j += c == 'Y'
            letters.append(c)
            positions.setdefault((path[i], path[j]), i + j)
    extra = {loc for key, loc in positions.items() if key not in selected}
    # Keep all existing cuts at the exact original positions, including
    # a possible final T instead of the indistinguishable starting pair.
    cuts, length = set(), 0
    for letter in minimum_word:
        if letter == 'T':
            cuts.add(length)
        else:
            length += 1
    for loc in sorted(extra):
        cuts.add(loc)
        yield ''.join(('T' if t in cuts else '') + c
                      for t, c in enumerate(letters + ['']))


def run():
    states = half = 0
    for k in range(1, 6):
        for g in product((2, 3), repeat=k):
            M = 2 * (sum(g) + k)
            row = dict(groups=g, states={})
            for mode in ('all', 'beat', 'full'):
                values, sample, size, clear = spectrum(g, g, mode, 30_000_000 - states)
                states += size
                row['states'][mode] = size
                row[mode] = values
                if mode == 'all':
                    row['words'] = [sample(p) for p in range(M + 2)]
                    lo = next(p for p, count in enumerate(values) if count)
                if mode == 'full':
                    row['common'] = sample(lo)
                clear()
            lo0 = (2 * k + 2) // 3
            row['miss_all'] = [p for p, v in enumerate(row['all']) if bool(v) != (lo0 <= p <= M)]
            row['miss_beat'] = [p for p, v in enumerate(row['beat']) if bool(v) != (k <= p <= M-k+1)]
            tests = [w for w in row['words'] if w is not None]
            if row['common'] is not None:
                extended = [row['common'], *fixed_order(g, row['common'])]
                assert [w.count('T') for w in extended] == list(range(lo, M + 1))
                tests.extend(extended)
            for w in tests:
                p = w.count('T')
                table = compile_table(g, g, {p: w})
                assert replay(g, g, M + 1, p, table) == w
                half += 2 * len(w)
                assert half <= 20_000_000
            row['half'] = sum(2 * len(w) for w in tests)
            print(json.dumps(row, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    run()
