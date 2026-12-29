"""Exact eight-beat tree. Each new transition and prompt has weight 256."""
from fractions import Fraction
from functools import cache
from math import gcd

PATHS = {4: ('00100-0', '000-101'), 8: ('001-1', '000-1')}
START = ((3, 1, 1, 3), (1, 3, 3, 1))


def advance(w, k):
    a, b, c, d = w
    # Mix the truth, then the orientation, then emit a prompt.
    a, b, c, d = 3*a+c, 3*b+d, a+3*c, b+3*d
    a, b, c, d = ((16-k)*a+k*b, k*a+(16-k)*b,
                  (16-k)*c+k*d, k*c+(16-k)*d)
    return ((3*a, b, c, 3*d), (a, 3*b, 3*c, d))


def split(w):
    a, b, c, d = w
    return (a, b, 0, 0), (0, 0, c, d)


def mistake(w):
    return 8 * min(w[0]+w[1], w[2]+w[3])


def evaluate(k, price):
    def visit(w, left):
        if not left:
            loss = mistake(w)
            delta = loss - price*sum(w)
            return loss-max(delta, 0), (sum(w) if delta > 0 else 0), delta
        g = gcd(*w)
        value, reads, delta = node(tuple(a//g for a in w), left)
        return value*g, reads*g, delta*g

    @cache
    def node(w, left):
        scale = 256**left
        size = sum(w)*scale
        skip, reads = mistake(w)*scale, 0
        for child in advance(w, k):
            v, r, _ = visit(child, left-1)
            skip += v
            reads += r
        take, paid = price*size, size
        for labelled in split(w):
            for child in advance(labelled, k):
                v, r, _ = visit(child, left-1)
                take += v
                paid += r
        delta = skip-take
        return (take, paid, delta) if delta > 0 else (skip, reads, delta)

    result = [visit(w, 7) for w in START]
    if result[0] != result[1]:
        raise ValueError('initial symmetry')
    total = 16 * 256**7
    root = [Fraction(sum(column), total) for column in zip(*result)]
    root.insert(2, int(root[-1] > 0))

    def replay(path):
        reachable = True
        w = START[int(path[0])]
        for i in range(0, len(path), 2):
            left = 7-i//2
            gap = visit(w, left)[2]
            if i == len(path)-1:
                break
            label = path[i+1]
            if (label != '-') != (gap > 0):
                reachable = False
            if label != '-':
                w = split(w)[int(label)]
            w = advance(w, k)[int(path[i+2])]
        return [path, Fraction(sum(w), 16*256**(7-left)), int(reachable),
                Fraction(sum(w[:2]), sum(w)), Fraction(mistake(w), sum(w)),
                Fraction(gap, sum(w)*256**left)]

    records = [replay(h) for h in PATHS[price]]
    node.cache_clear()
    return root, records


def control(k, rule):
    def walk(w, hints):
        t = len(hints)
        extra = (t == 3 and rule in ('frozen', 'recoded') and
                 hints[0] != hints[1] == hints[2])
        take = (t == 1 and rule != 'none') or extra
        amount = (8*sum(w) if take else mistake(w))*256**(8-t)
        if t < 8:
            invert = int(k > 8 and rule == 'recoded' and t % 2 == 1)
            for z in split(w) if take else (w,):
                for y, v in enumerate(advance(z, k)):
                    amount += walk(v, hints + (y ^ invert,))
        return amount
    return Fraction(sum(walk(w, (y,)) for y, w in enumerate(START)), 16*256**7)


def tables():
    roots = ['k,c,loss,reads,first,gap,once,none,frozen,recoded']
    prefixes = ['k,c,path,mass,reachable,p_zero,risk,gap']
    pairs = {}
    for k in range(17):
        for c in PATHS:
            root, records = evaluate(k, c)
            costs = [control(k, r) for r in ('once', 'none', 'frozen', 'recoded')] if c == 8 else []
            if costs and root[0] > min(costs):
                raise ValueError('control wins')
            pairs[k, c] = root
            if k >= 8 and pairs[16-k, c] != root:
                raise ValueError('orientation recoding')
            roots.append(','.join(map(str, [k, c] + root + (costs or ['']*4))))
            for record in records:
                prefixes.append(','.join(map(str, [k, c] + record)))
    return roots, prefixes


if __name__ == '__main__':
    from pathlib import Path
    for name, rows in zip(('drift.csv', 'paths.csv'), tables()):
        Path(name).write_text('\n'.join(rows) + '\n')
