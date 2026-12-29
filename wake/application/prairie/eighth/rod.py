"""Exhaustive asynchronous pump with just one obstructed edge."""
from functools import cache
from itertools import permutations
import json
from contact import swaps
from masks import strings, digits, targets, enumerator


def machine(c, s, j, b):
    @cache
    def finish(p, end):
        # Two integer bitsets for sorted and jammed outcomes.
        good = jam = 0
        if c[p[s]] != end:
            g, h = finish(p, 1-end)
            good, jam = g << 1, h << 1
        blocked = j-1 if end == b else j
        for i, q in swaps(p):
            if i != blocked:
                g, h = finish(q, end)
                good |= g
                jam |= h
        if not (good or jam):
            return (1, 0) if p == tuple(range(len(p))) else (0, 1)
        return good, jam
    return finish


def through(p):
    return all(max(p[:i]) >= i for i in range(1, len(p)))


def rows():
    for n in range(3, 7):
        ps = list(permutations(range(n)))
        full = list(map(through, ps))
        for c in strings(n):
            attainable = [targets(p, c)[1] for p in ps]
            for s in range(n):
                plain = enumerator(c, [int(i in (s-1, s)) for i in range(n-1)])
                loose = list(map(plain, ps))
                plain.cache_clear()
                for j in range(1, n-1):
                    for b in range(2):
                        finish = machine(c, s, j, b)
                        row = dict(n=n, colour=digits(c), s=s+1, j=j+1, b=b,
                                   total=len(ps), jam=0, jam_only=0, multi=0,
                                   A=0, B=0, C=0, through_B=0, max_B=0, max_C=0)
                        for k, p in enumerate(ps):
                            g, h = finish(p, c[p[s]])
                            row['jam'] += bool(h)
                            row['jam_only'] += not g
                            row['multi'] += g.bit_count() > 1
                            if h or g.bit_count() != 1 or g < 4:
                                continue
                            d = g.bit_length()-1
                            row['A'] += 1
                            entry = [digits(x+1 for x in p), d, loose[k], attainable[k]]
                            row.setdefault('first_A', entry)
                            if not (loose[k] & ~g):
                                continue
                            row['B'] += 1
                            row['through_B'] += full[k]
                            row['max_B'] = max(row['max_B'], d)
                            row.setdefault('first_B', entry)
                            if not (attainable[k] & g):
                                row['C'] += 1
                                row['max_C'] = max(row['max_C'], d)
                                row.setdefault('first_C', entry)
                        if finish.cache_info().currsize >= 2_000_000:
                            raise RuntimeError("unresolved")
                        finish.cache_clear()
                        yield row


if __name__ == '__main__':
    for row in rows():
        print(json.dumps(row, separators=(',', ':')))
