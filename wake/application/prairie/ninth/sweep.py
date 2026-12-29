"""Two directional first-stop readings. A 1 denotes an open switch."""
from itertools import product
import json


def endpoints(x):
    return (x.index('0')+1, x.rindex('0')+1) if '0' in x else (0, 0)


def lessons(n, kind):
    ones = '1'*n
    result = {ones}
    for i in range(n):
        result.add('1'*i + '0' + '1'*(n-i-1))
        if kind == 'P':
            for j in range(i+1, n):
                result.add('1'*i+'0'+'1'*(j-i-1)+'0'+'1'*(n-1-j))
        if kind == 'S':
            result.update(['0'*(i+1)+'1'*(n-i-1), '1'*i+'0'*(n-i)])
    return result


def masks(rows):
    out = {}
    for i, row in enumerate(rows):
        for k, value in enumerate(row):
            out[k, value] = out.get((k, value), 0) | (1 << i)
    return out


def setup(xs, book, link):
    n = len(xs[0])
    ext = [tuple(x) + endpoints(x) for x in xs]
    all_rows = masks(ext)
    shown = sum(1 << i for i, x in enumerate(xs) if x in book)
    # Sanity check: the input clips by themselves must give exact readings.
    for i, row in enumerate(ext):
        for a in range(n):
            for b in range(a):
                if not shown & all_rows[a, row[a]] & all_rows[b, row[b]]:
                    raise ValueError('unseen input pair')
        for k in [n, n+1]:
            candidates = [v for v in range(n+1)
                          if all(shown & all_rows[k, v] & all_rows[a, row[a]]
                                 for a in range(n))]
            if candidates != [row[k]]:
                raise ValueError('not exact', row, candidates)
    allowed = 0
    for i, row in enumerate(ext):
        if not link or shown & all_rows[n, row[n]] & all_rows[n+1, row[n+1]]:
            allowed |= 1 << i
    return allowed, [(a, a & shown) for a in all_rows.values()]


def evaluate(prepared, act, whole):
    free, contacts = prepared
    y0 = y1 = free
    for domain, examples in contacts:
        if not examples & act:
            y1 &= ~domain
        if not examples & ~act:
            y0 &= ~domain
    missing = (act & ~y1) | (whole & ~act & ~y0)
    return missing, y0 & y1, whole & ~(y0 | y1)


def form(inputs, t):
    # Test the statement directly: pure first or pure last at every record.
    for j in range(len(inputs[0])):
        if all(x[j] == v for x, v in zip(inputs, t)) or all(x[j] != v for x, v in zip(inputs, t)):
            return True
    ends = [endpoints(x) for x in inputs]
    colours = masks(ends)
    ones = int(t[::-1], 2)
    covered = 0
    for a in colours.values():
        if not (a & ones and a & ~ones):
            covered |= a
    return covered == (1 << len(inputs))-1


def small(n):
    xs = [''.join(x) for x in product('01', repeat=n)]
    whole = (1 << len(xs))-1
    books = [('full', set(xs), True), ('P', lessons(n, 'P'), True),
             ('S', lessons(n, 'S'), True), ('cut', lessons(n, 'S'), False)]
    prepared = [setup(xs, b, link) for name, b, link in books]
    stats = [dict(n=n, mode=name, trained=len(b), tables=0, passed=0,
                  lost_rows=0, undecided_rows=0, empty_rows=0, wrong_only=0,
                  relative_loss=0, relative_gain=0, first_loss=None, first_gain=None,
                  form_errors=0, first_form=None) for name, b, link in books]
    for bits in product('01', repeat=len(xs)):
        t = ''.join(bits)
        a = int(t[::-1], 2)
        match = form(xs, t)
        for i, s in enumerate(stats):
            lost, uncertain, empty = evaluate(prepared[i], a, whole)
            ok = not (lost | uncertain)
            if i == 0:
                reference = ok
            s['tables'] += 1
            s['passed'] += ok
            s['lost_rows'] += lost.bit_count()
            s['undecided_rows'] += uncertain.bit_count()
            s['empty_rows'] += empty.bit_count()
            s['wrong_only'] += (lost & ~empty).bit_count()
            if ok != match:
                s['form_errors'] += 1
                s['first_form'] = s['first_form'] or t
            if reference and not ok:
                s['relative_loss'] += 1
                m = lost | uncertain
                if s['first_loss'] is None:
                    s['first_loss'] = [t, xs[(m & -m).bit_length()-1]]
            if ok and not reference:
                s['relative_gain'] += 1
                s['first_gain'] = s['first_gain'] or t
    yield from stats


def group(n, i, j):
    if i == 0:
        yield '1'*n
        return
    middle = max(0, j-i-1)
    for v in '01'[:1+bool(middle)]:
        yield '1'*(i-1)+'0'+v*middle+'0'*int(j > i)+'1'*(n-j)


def long(n, kind, linked):
    book = lessons(n, kind)
    lines = [tuple(x)+endpoints(x)+(int('0' not in x),) for x in book]
    pairs = {(i, j): {(r[i], r[j]) for r in lines}
             for i in range(n+3) for j in range(i+1, n+3)}
    if not linked:
        del pairs[n, n+1]
    for i in range(n):
        for j in range(i+1, n):
            if len(pairs[i, j]) != 4:
                raise ValueError('missing input pair')
    s = dict(n=n, mode=kind if linked else 'cut', trained=len(lines), groups=0,
             total=0, passed=0, lost=0, first_loss=None)
    ends = [(0, 0)] + [(i, j) for i in range(1, n+1) for j in range(i, n+1)]
    for i, j in ends:
        count = 1 << max(0, j-i-1)
        extrema = list(group(n, i, j))
        # Each input-to-reading or input-to-action contact sees just one bit.
        # All variable interior bits take both values over the two endpoints.
        for col, value in ((n, i), (n+1, j)):
            for k in range(n):
                if any((x[k], value) not in pairs[k, col] for x in extrema):
                    raise ValueError('missing true reading')
            for other in range(n+1):
                if other == value:
                    continue
                if not any(all((x[k], other) not in pairs[k, col] for x in extrema)
                           for k in range(n)):
                    raise ValueError('competitor not excluded')
        s['groups'] += 1
        s['total'] += count
        if linked and (i, j) not in pairs[n, n+1]:
            s['lost'] += count
            s['first_loss'] = s['first_loss'] or [i, j]
            continue
        true = int(i == 0)
        for x in extrema:
            choices = [a for a in (0, 1) if all((v, a) in pairs[k, n+2]
                                                 for k, v in enumerate(tuple(x)+(i, j)))]
            if choices != [true] or (i, 1-true) in pairs[n, n+2]:
                raise ValueError('action not settled at first stop')
        s['passed'] += count
    return s


def rows():
    for n in range(2, 5):
        yield from small(n)
    for n in range(2, 21):
        for kind, link in [('P', True), ('S', True), ('S', False)]:
            yield long(n, kind, link)


if __name__ == '__main__':
    for row in rows():
        print(json.dumps(row, separators=(',', ':')))
