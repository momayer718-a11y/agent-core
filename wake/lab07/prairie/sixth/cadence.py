"""Count all words until first necessity. Merge identical live pairs by layer."""
from search import masks, rain
from film import write, history


def decode(word, mode):
    return [(i%3 == 0, int(k)//2, int(k)%2)
            if i%3 or mode == 'all' or (mode == 'skip' and i) else None
            for i, k in enumerate(word)]


def count(w, mode, budget):
    x = w//2
    v = 2*w+x
    col, rows, split = masks(w, 4)
    low = rows[2] | rows[3]
    target = low & col[x]
    left = (1 << (x+1)) - 1
    right = (1 << w) - (1 << x)
    zig = (left << (2*w)) | (right << (3*w))
    zag = (right << (2*w)) | (left << (3*w))
    def route(m):
        return m & zig == zig or m & zag == zag

    def straight(m):
        return any(m & r == r for r in rows)

    def hit(m, k, side):
        if not side:
            return rain(m, col, split, k//2, k%2)
        stripe = m & rows[k//2]
        if not stripe:
            return m
        return m ^ (1 << (stripe.bit_length()-1) if k%2 else stripe & -stripe)

    full = (1 << (4*w))-1
    states = {(full, full): [1, '']}
    examined, denominator, totals = 0, 1, [0, 0, 0]
    examples = [None]*3
    layers = []
    for i in range(12):
        side = i % 3 == 0
        choices = 8 if side else 2*w
        if examined + len(states)*choices > budget:
            break
        add = [0, 0, 0]
        new = {}
        for (a, b), (n, prefix) in states.items():
            for k in range(choices):
                examined += 1
                u = hit(a, k, side)
                if not route(u):
                    continue
                z = b if side and (mode == 'none' or not i) else hit(b, k, side)
                # Before or at control death, both rows must still be intact in A.
                if b & target == target and u & low != low:
                    continue
                if z & target == target and z & low != low:
                    continue
                if not straight(u):
                    assert z & target != target
                    grade = 0 if straight(z) else 1 + int(route(z | target))
                    for j in range(grade+1):
                        add[j] += n
                        if examples[j] is None:
                            s = prefix + str(k)
                            examples[j] = [s] + [history(w, 4, [(v, 2)], decode(s, m))
                                                  for m in ('all', mode)]
                    continue
                key = u, z
                if key not in new:
                    new[key] = [0, prefix + str(k)]
                new[key][0] += n
        denominator *= choices
        totals = [t*choices+c for t, c in zip(totals, add)]
        layers.append([len(states), len(new), add, totals, denominator])
        states = new
    return [w, mode, examined, layers, examples]


def cadence():
    left = 3000000
    for w in (3, 4, 5):
        for mode in ('skip', 'none'):
            rec = count(w, mode, left)
            yield rec
            left -= rec[2]
            if len(rec[3]) < 12:
                return


if __name__ == '__main__':
    write(cadence())
